# -*- coding: utf-8 -*-
"""I5-K-03: repeat selected control/scaling runs and check stability."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "iteration4"))
sys.path.insert(0, str(ROOT / "scripts" / "iteration5"))

from resource_milp import solve_resource_milp  # noqa: E402

SCENARIOS = ROOT / "data" / "processed" / "i5" / "scaling_scenarios_v1.json"
OUT = ROOT / "data" / "processed" / "i5" / "repeat_controls.json"
SELECTED = ["edu_base_1x", "synth_base_2x", "synth_deficit_2x"]
REPS = 3


def main() -> int:
    payload = json.loads(SCENARIOS.read_text(encoding="utf-8"))
    by_id = {s["scenario_id"]: s for s in payload["scenarios"]}
    rows = []
    all_ok = True
    for sid in SELECTED:
        s = by_id[sid]
        objs = []
        statuses = []
        for _ in range(REPS):
            r = solve_resource_milp(s["case"], s["q"], time_limit_s=120.0)
            objs.append(r.objective)
            statuses.append(r.status)
        stable_status = len(set(statuses)) == 1
        stable_obj = len({round(o, 10) if o is not None else None for o in objs}) == 1
        ok = stable_status and stable_obj
        all_ok = all_ok and ok
        rows.append(
            {
                "scenario_id": sid,
                "reps": REPS,
                "statuses": statuses,
                "objectives": objs,
                "stable": ok,
            }
        )
    out = {"scope": "I5-K-03 repeat selected runs", "all_stable": all_ok, "rows": rows}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
