"""Reproduce the frozen I5-A-13 holdout without retraining."""

import hashlib
import itertools
import json
import math
import platform
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

import highspy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FROZEN_SHA = "6230934bd8172dc929126679a1fa58ea9b370965bc900b0ff95c6594be90de8e"
DATA = "data/processed/i5/"
sys.path.insert(0, str(HERE.parent))
from validate_plan import validate_plan
from score_plan import score_plan


def blob(ref, path):
    return subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=ROOT)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def signatures(case, q_rows):
    return {
        (case["orders"][r["order_id"]]["demand_t"], r["value"],
         tuple(case["recipes"][r["recipe_id"]]["usage_t_per_t"][k] for k in "ABC"))
        for r in q_rows
    }


def reference(case, q):
    scores = []
    orders = case["orders"]
    for recipes in itertools.product(*(o["candidates"] for o in orders.values())):
        plan = [dict(order_id=o, recipe_id=r) for o, r in zip(orders, recipes, strict=True)]
        if validate_plan(case, plan)["valid"]:
            scores.append(score_plan(case, plan, q))
    return dict(feasible_count=len(scores), optimum=max(scores, default=None))


def evaluate(case, q_rows, q, plan, proposed_status, details, options, bridge, expected):
    check = validate_plan(case, plan) if plan else None
    valid = check is not None and check["valid"]
    initial = score_plan(case, plan, q) if valid else None
    pairs, explicit_q = bridge._pairs_and_model(case, q_rows)
    solver = bridge.build_highs(case, explicit_q, pairs)
    effective = {}
    for key, value in options.items():
        status = solver.setOptionValue(key, value)
        read_status, observed = solver.getOptionValue(key)
        if status != highspy.HighsStatus.kOk or read_status != highspy.HighsStatus.kOk or observed != value:
            raise RuntimeError(f"Could not apply {key}={value}; read back {observed}")
        effective[key] = observed
    submitted = None
    if valid:
        solution = highspy.HighsSolution()
        solution.col_value = bridge.plan_to_x(pairs, plan)
        submitted = str(solver.setSolution(solution))

    run_status = str(solver.run())
    final_status = str(solver.getModelStatus())
    sol = solver.getSolution()
    final_plan, final = None, None
    if sol.value_valid:
        final_plan = [dict(order_id=o, recipe_id=r)
                      for (o, r), x in zip(pairs, sol.col_value, strict=True) if x > 0.5]
        final = score_plan(case, final_plan, q)
        if not math.isclose(final, -solver.getInfo().objective_function_value,
                            abs_tol=1e-8, rel_tol=1e-9):
            raise RuntimeError("HiGHS and T06 objectives differ")
    if expected is None:
        agrees = final is None and final_status == "HighsModelStatus.kInfeasible"
    else:
        agrees = (final is not None and final_status == "HighsModelStatus.kOptimal"
                  and math.isclose(final, expected, abs_tol=1e-8, rel_tol=1e-9))
    if not agrees:
        raise RuntimeError(f"Solver result differs from enumeration: {final_status}, {final}")
    return dict(
        proposal_status=proposed_status, start_status="valid" if valid else "invalid" if plan else "no_plan",
        start_plan=plan, validation=check, start_objective=initial, proposal_details=details,
        set_solution_status=submitted, effective_options=effective, run_status=run_status,
        final_status=final_status, final_plan=final_plan, final_objective=final,
    )


def main():
    raw = (HERE / "I5-A-13_holdout.json").read_bytes().replace(b"\r\n", b"\n")
    if sha(raw) != FROZEN_SHA:
        raise RuntimeError("Frozen input hash differs")
    fixture = json.loads(raw)
    ref = fixture["source_commit"]
    saved_model = blob(ref, DATA + "start_model.json")
    if sha(saved_model) != fixture["model_sha256"]:
        raise RuntimeError("Saved model hash differs")
    model = json.loads(saved_model)["model"]
    report = json.loads(blob(ref, DATA + "start_model_report.json"))
    prior = json.loads(blob(ref, DATA + "scaling_scenarios_v1.json"))["scenarios"]
    ids = {row["scenario_id"] for row in fixture["instances"]}
    template = {k: fixture[k] for k in ("orders", "recipes")}
    q_rows = fixture["q"]
    q = {(r["order_id"], r["recipe_id"]): r["value"] for r in q_rows}
    overlap = signatures(template, q_rows) & set().union(
        *(signatures(s["case"], s["q"]) for s in prior))
    if overlap or ids & {s["scenario_id"] for s in prior}:
        raise RuntimeError("Holdout overlaps the published scenario IDs or candidate signatures")

    paths = {
        "resource_milp.py": "scripts/iteration4/resource_milp.py",
        "train_start_model.py": "scripts/iteration5/train_start_model.py",
        "warm_start_highspy.py": "scripts/iteration5/warm_start_highspy.py",
    }
    with tempfile.TemporaryDirectory(prefix="shihta-a13-") as work:
        for name, path in paths.items():
            (Path(work) / name).write_bytes(blob(ref, path))
        sys.path.insert(0, work)
        import resource_milp
        import train_start_model
        import warm_start_highspy as bridge

        results = []
        for scenario in fixture["instances"]:
            case = {**template, "stocks": scenario["stocks"]}
            baseline = reference(case, q)
            greedy = resource_milp.solve_greedy_quality(case, q_rows)
            ml, details = train_start_model.propose_plan(model, case, q_rows)
            modes = {}
            for name, plan, status, diagnostics in (
                ("heuristic", greedy.plan, greedy.status, None),
                ("ml", ml, "proposed", details),
            ):
                modes[name] = evaluate(case, q_rows, q, plan, status, diagnostics,
                                       fixture["solver_options"], bridge, baseline["optimum"])
            results.append({**scenario, "reference": baseline, "modes": modes})
    print(json.dumps(dict(
        source_commit=ref, fixture_sha256=sha(raw), model_sha256=sha(saved_model),
        versions=dict(python=platform.python_version(), platform=platform.platform(),
                      highspy=version("highspy"), highs=highspy.Highs().version(),
                      numpy=version("numpy"), scipy=version("scipy")),
        published_train_ids=report["train_scenarios"], published_test_ids=report["test_scenarios"],
        shared_candidate_signature_count=len(overlap), results=results,
    ), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
