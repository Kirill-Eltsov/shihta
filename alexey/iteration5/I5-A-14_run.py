"""Run the frozen A14 protocol and write a JSON journal."""

import argparse
import hashlib
import itertools
import json
import math
import platform
import statistics
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns

import highspy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROTOCOL_SHA = "acd11ec5bc5460b5734b7973b9f31d0b36126e7a4624e701495b96385bae4c6e"
sys.path.insert(0, str(HERE.parent))
from validate_plan import validate_plan
from score_plan import score_plan


def blob(ref, path):
    return subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=ROOT)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def set_checked(solver, key, value):
    applied = solver.setOptionValue(key, value)
    status, observed = solver.getOptionValue(key)
    if applied != highspy.HighsStatus.kOk or status != highspy.HighsStatus.kOk or observed != value:
        raise RuntimeError(f"Cannot confirm {key}={value}: {applied}, {status}, {observed}")
    return observed


def plan_from_vector(pairs, vector):
    return [dict(order_id=o, recipe_id=r)
            for (o, r), x in zip(pairs, vector, strict=True) if x > 0.5]


def event_result(observations, final, target, overrun):
    if observations:
        return dict(status="observed_callback", time_s=observations[0]["time_s"])
    if final is not None and (target is None or final["objective"] >= target - 1e-8):
        return dict(status="final_observation_upper_bound", time_s=None, upper_bound_s=final["time_s"])
    return dict(status="unavailable_at_deadline" if overrun else "not_reached", time_s=None)


def run_case(fixture, case_row, target, mode, protocol, model, greedy, propose, bridge):
    start_ns = perf_counter_ns()

    def elapsed():
        return (perf_counter_ns() - start_ns) / 1e9

    budget = protocol["budget_s"]
    case = {k: fixture[k] for k in ("orders", "recipes")}
    case["stocks"] = case_row["stocks"]
    q_rows = fixture["q"]
    pairs, q = bridge._pairs_and_model(case, q_rows)
    plan, diagnostic, proposal = [], None, "not_requested"
    t = elapsed()
    try:
        if mode == "heuristic":
            result = greedy(case, q_rows)
            plan, proposal = result.plan, result.status
        elif mode == "ml":
            plan, _ = propose(model, case, q_rows)
            proposal = "proposed"
    except Exception as exc:
        proposal, diagnostic = "generator_error", str(exc)
    generation_s = elapsed() - t if mode != "cold" else None
    validation = validate_plan(case, plan) if plan else None
    valid = validation is not None and validation["valid"]
    start_objective = score_plan(case, plan, q) if valid else None
    start_status = (
        "not_requested" if mode == "cold" else "valid" if valid else "invalid" if plan else "no_plan"
    )
    callbacks, log_lines = [], []

    def incumbent(event):
        observed = elapsed()
        vector = list(event.data_out.mip_solution)
        callbacks.append((observed, vector))

    def interrupt(event):
        if elapsed() >= budget:
            event.interrupt()

    def logging(event):
        message = event.message.strip()
        tokens = ("mip start", "user-supplied", "user supplied", "user solution")
        if any(token in message.lower() for token in tokens):
            log_lines.append(dict(time_s=elapsed(), message=message))

    def fresh_solver():
        solver = bridge.build_highs(case, q, pairs)
        options = {k: set_checked(solver, k, v) for k, v in protocol["solver_options"].items()}
        solver.cbLogging += logging
        solver.cbMipImprovingSolution += incumbent
        solver.cbMipInterrupt += interrupt
        return solver, options

    t = elapsed()
    solver, effective = fresh_solver()
    setup_s = elapsed() - t
    submitted, submission_s = None, None
    if valid and elapsed() < budget:
        t = elapsed()
        candidate = highspy.HighsSolution()
        candidate.col_value = bridge.plan_to_x(pairs, plan)
        status = solver.setSolution(candidate)
        submitted, submission_s = str(status), elapsed() - t
        if status != highspy.HighsStatus.kOk:
            t = elapsed()
            solver, effective = fresh_solver()
            setup_s += elapsed() - t
    run_status, final_status = None, "not_started_budget_exhausted"
    final, raw_metrics = None, None
    remaining = budget - elapsed()
    if remaining > 0:
        effective["time_limit"] = set_checked(solver, "time_limit", remaining)
        if elapsed() < budget:
            run_status = str(solver.run())
            final_status = str(solver.getModelStatus())
            solution = solver.getSolution()
            info = solver.getInfo()
            if solution.value_valid:
                final_plan = plan_from_vector(pairs, solution.col_value)
                objective = score_plan(case, final_plan, q)
                if not math.isclose(objective, -info.objective_function_value,
                                    abs_tol=1e-8, rel_tol=1e-9):
                    raise RuntimeError("Final objective differs from independent score")
                final = dict(plan=final_plan, objective=objective, time_s=elapsed())
            bound = -info.mip_dual_bound if math.isfinite(info.mip_dual_bound) else None
            raw_metrics = dict(
                objective=None if final is None else final["objective"],
                upper_bound=bound,
                relative_gap=info.mip_gap if final is not None and math.isfinite(info.mip_gap) else None,
            )
    full_s = elapsed()
    overrun = full_s > budget
    observations = []
    for observed, vector in callbacks:
        if observed > budget or len(vector) != len(pairs):
            continue
        observed_plan = plan_from_vector(pairs, vector)
        if validate_plan(case, observed_plan)["valid"]:
            observations.append(dict(time_s=observed, objective=score_plan(case, observed_plan, q),
                                     matches_start=valid and bridge.plan_to_x(pairs, observed_plan)
                                     == bridge.plan_to_x(pairs, plan)))
    in_budget_final = final if final is not None and final["time_s"] <= budget else None
    first = event_result(observations, in_budget_final, None, overrun)
    threshold = (
        dict(status="not_applicable_infeasible_control", time_s=None)
        if target is None else event_result(
            [x for x in observations if x["objective"] >= target - 1e-8],
            in_budget_final, target, overrun)
    )
    metrics = raw_metrics if not overrun else None
    return dict(
        start_status=start_status, proposal_status=proposal, diagnostic=diagnostic,
        start_plan=plan, start_validation=validation, start_objective=start_objective,
        start_generation_s=generation_s, setup_s=setup_s, submission_s=submission_s,
        set_solution_status=submitted, effective_options=effective,
        use_evidence=dict(log_lines=log_lines, callbacks=observations),
        first_feasible=first, quality_target_event=threshold,
        run_status=run_status, final_status=final_status, final_plan=final,
        budget_metrics=metrics,
        budget_metrics_status=("unavailable_at_deadline" if overrun else
                               "no_incumbent" if final is None else "available"),
        full_s=full_s, overrun=overrun,
    )


def summarize(rows):
    pairs = {}
    for row in rows:
        pairs.setdefault((row["scenario"], row["repetition"]), {})[row["mode"]] = row
    comparisons = []
    for scenario in dict.fromkeys(row["scenario"] for row in rows):
        for comparator in ("heuristic", "cold"):
            for metric in ("first_feasible", "quality_target_event", "full_s"):
                deltas = []
                for (sid, rep), modes in pairs.items():
                    if sid != scenario:
                        continue
                    a, b = modes["ml"], modes[comparator]
                    x, y = (a.get(metric), b.get(metric))
                    if metric != "full_s":
                        if not x or not y:
                            continue
                        x, y = x["time_s"], y["time_s"]
                    if x is not None and y is not None:
                        deltas.append(dict(repetition=rep, delta_ms=(x - y) * 1000))
                values = [x["delta_ms"] for x in deltas]
                comparisons.append(dict(
                    scenario=scenario, comparator=comparator, metric=metric, pairs=deltas,
                    median_ms=statistics.median(values) if values else None,
                    min_ms=min(values, default=None), max_ms=max(values, default=None),
                    signs=dict(negative=sum(x < 0 for x in values),
                               zero=sum(x == 0 for x in values), positive=sum(x > 0 for x in values)),
                ))
    return comparisons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    protocol_raw = (HERE / "I5-A-14_protocol.json").read_bytes().replace(b"\r\n", b"\n")
    if sha(protocol_raw) != PROTOCOL_SHA:
        raise RuntimeError("Frozen protocol hash differs")
    protocol = json.loads(protocol_raw)
    ref = protocol["kirill_commit"]
    fixture_raw = blob(protocol["a13_commit"], "alexey/iteration5/I5-A-13_holdout.json")
    fixture = json.loads(fixture_raw)
    model_raw = blob(ref, "data/processed/i5/start_model.json")
    if sha(fixture_raw) != protocol["fixture_sha256_lf"] or sha(model_raw) != protocol["model_sha256"]:
        raise RuntimeError("Pinned input hash differs")
    model = json.loads(model_raw)["model"]
    targets = {s["id"]: s["target"] for s in protocol["scenarios"]}
    paths = {
        "resource_milp.py": "scripts/iteration4/resource_milp.py",
        "train_start_model.py": "scripts/iteration5/train_start_model.py",
        "warm_start_highspy.py": "scripts/iteration5/warm_start_highspy.py",
    }
    with tempfile.TemporaryDirectory(prefix="shihta-a14-") as work:
        for name, path in paths.items():
            (Path(work) / name).write_bytes(blob(ref, path))
        sys.path.insert(0, work)
        from resource_milp import solve_greedy_quality
        from train_start_model import propose_plan
        import warm_start_highspy as bridge

        rows, reference = [], {}
        for scenario in fixture["instances"]:
            case = {k: fixture[k] for k in ("orders", "recipes")} | {"stocks": scenario["stocks"]}
            q = {(r["order_id"], r["recipe_id"]): r["value"] for r in fixture["q"]}
            orders = case["orders"]
            scores = []
            for choices in itertools.product(*(o["candidates"] for o in orders.values())):
                plan = [dict(order_id=o, recipe_id=r) for o, r in zip(orders, choices, strict=True)]
                if validate_plan(case, plan)["valid"]:
                    scores.append(score_plan(case, plan, q))
            sid = scenario["scenario_id"]
            reference[sid] = max(scores, default=None)
            if scores and not math.isclose(targets[sid], .995 * max(scores), abs_tol=1e-8):
                raise RuntimeError(f"Frozen threshold does not match enumeration for {sid}")
            if not scores and targets[sid] is not None:
                raise RuntimeError(f"Infeasible control must have no target: {sid}")
        for rep in range(1, protocol["repetitions"] + 1):
            for i, scenario in enumerate(fixture["instances"]):
                sid = scenario["scenario_id"]
                order = protocol["mode_orders"][(rep - 1 + i) % len(protocol["mode_orders"])]
                for position, mode in enumerate(order, 1):
                    row = dict(scenario=sid, repetition=rep, position=position, mode=mode)
                    try:
                        row.update(run_case(fixture, scenario, targets[sid], mode, protocol,
                                            model, solve_greedy_quality, propose_plan, bridge))
                    except Exception as exc:
                        row.update(error=type(exc).__name__ + ": " + str(exc),
                                   budget_metrics_status="run_error")
                    rows.append(row)

    data = dict(
        protocol=protocol, protocol_sha256_lf=sha(protocol_raw), fixture_sha256_lf=sha(fixture_raw),
        model_sha256=sha(model_raw),
        kirill_source_hashes={path: sha(blob(ref, path)) for path in paths.values()},
        t06_hashes={f"alexey/{name}": sha((HERE.parent / name).read_bytes().replace(b"\r\n", b"\n"))
                    for name in ("validate_plan.py", "score_plan.py")},
        k13_journal_sha256=sha(blob(ref, "data/processed/i5/warm_start_modes.json")),
        environment=dict(python=platform.python_version(), platform=platform.platform(),
                         highspy=version("highspy"), highs=highspy.Highs().version(),
                         numpy=version("numpy"), scipy=version("scipy")),
        reference=reference, rows=rows, comparisons=summarize(rows),
    )
    args.out.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(rows)} scheduled runs, {sum('error' in r for r in rows)} errors, "
          f"{sum(bool(r.get('overrun')) for r in rows)} overruns")
    return int(any("error" in row for row in rows))


if __name__ == "__main__":
    sys.exit(main())
