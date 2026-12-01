# -*- coding: utf-8 -*-
"""I5-K-13: run three warm-start modes on the control demo instance."""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import highspy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "iteration4"))
sys.path.insert(0, str(ROOT / "scripts" / "iteration5"))

from resource_milp import solve_greedy_quality, validate_plan  # noqa: E402
from train_start_model import propose_plan  # noqa: E402
from warm_start_highspy import _pairs_and_model, build_highs, plan_to_x  # noqa: E402

SCENARIOS = ROOT / "data" / "processed" / "i5" / "scaling_scenarios_v1.json"
MODEL = ROOT / "data" / "processed" / "i5" / "start_model.json"
API = ROOT / "data" / "processed" / "i5" / "warm_start_api.json"
OUT = ROOT / "data" / "processed" / "i5" / "warm_start_modes.json"
DEMO_ID = "edu_base_1x"


def _solve(case, q_rows, start_plan=None):
    pairs, q = _pairs_and_model(case, q_rows)
    h = build_highs(case, q, pairs)
    set_status = None
    if start_plan is not None:
        sol = highspy.HighsSolution()
        sol.col_value = plan_to_x(pairs, start_plan)
        set_status = str(h.setSolution(sol))
    t0 = time.perf_counter()
    run_status = str(h.run())
    wall = time.perf_counter() - t0
    sol_out = h.getSolution()
    col_value = list(sol_out.col_value) if sol_out is not None else []
    plan = [{"order_id": o, "recipe_id": r} for (o, r), x in zip(pairs, col_value) if x > 0.5]
    valid = validate_plan(case, plan)["valid"] if plan else False
    obj = None
    try:
        obj = -float(h.getInfo().objective_function_value)
    except Exception:
        pass
    return {
        "setSolution_status": set_status,
        "run_status": run_status,
        "model_status": str(h.getModelStatus()),
        "plan": plan,
        "valid": valid,
        "objective": obj,
        "wall_s": wall,
        "mip_node_count": getattr(h.getInfo(), "mip_node_count", None),
    }


def main() -> int:
    api = json.loads(API.read_text(encoding="utf-8"))
    if not api.get("mip_start_accepted"):
        out = {
            "scope": "I5-K-13 warm-start modes",
            "paused": True,
            "reason": "I5-K-11 did not confirm start acceptance",
        }
        OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 1

    payload = json.loads(SCENARIOS.read_text(encoding="utf-8"))
    scenario = next(s for s in payload["scenarios"] if s["scenario_id"] == DEMO_ID)
    case, q_rows = scenario["case"], scenario["q"]
    model = json.loads(MODEL.read_text(encoding="utf-8"))["model"]

    greedy = solve_greedy_quality(case, q_rows)
    ml_plan, _ = propose_plan(model, case, q_rows)

    modes = {
        "cold": _solve(case, q_rows, start_plan=None),
        "heuristic_warm": _solve(case, q_rows, start_plan=greedy.plan),
        "ml_warm": _solve(case, q_rows, start_plan=ml_plan),
    }
    for name, m in modes.items():
        m["mode"] = name

    out = {
        "scope": "I5-K-13 three warm-start modes",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scenario_id": DEMO_ID,
        "paused": False,
        "starts": {
            "heuristic_plan": greedy.plan,
            "ml_plan": ml_plan,
            "ml_valid": validate_plan(case, ml_plan)["valid"],
            "heuristic_valid": validate_plan(case, greedy.plan)["valid"] if greedy.plan else False,
        },
        "modes": modes,
        "all_valid_optimal": all(
            m["valid"] and m["objective"] is not None and abs(m["objective"] - 2.5) < 1e-6 for m in modes.values()
        ),
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "out": str(OUT),
        "all_valid_optimal": out["all_valid_optimal"],
        "summary": {k: {"obj": v["objective"], "valid": v["valid"], "wall": round(v["wall_s"], 4), "nodes": v["mip_node_count"]} for k, v in modes.items()},
    }, ensure_ascii=False, indent=2))
    return 0 if out["all_valid_optimal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
