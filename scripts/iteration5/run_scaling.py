# -*- coding: utf-8 -*-
"""I5-K-02: run scaling checks on I5_scaling_v1; keep timeout/infeasible visible."""
from __future__ import annotations

import hashlib
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "iteration4"))
sys.path.insert(0, str(ROOT / "scripts" / "iteration5"))

from resource_milp import (  # noqa: E402
    result_to_dict,
    solve_greedy_quality,
    solve_resource_milp,
    validate_plan,
)

SCENARIOS = ROOT / "data" / "processed" / "i5" / "scaling_scenarios_v1.json"
OUT_DIR = ROOT / "data" / "processed" / "i5"
JOURNAL = OUT_DIR / "scaling_journal.json"
TABLE = OUT_DIR / "scaling_results_table.md"
BUDGET_S = 120.0


def main() -> int:
    raw = SCENARIOS.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    payload = json.loads(raw)

    rows = []
    for s in payload["scenarios"]:
        case, q = s["case"], s["q"]
        t0 = time.perf_counter()
        milp = solve_resource_milp(case, q, time_limit_s=BUDGET_S)
        milp_wall = time.perf_counter() - t0
        milp_d = result_to_dict(milp)
        milp_d["wall_s"] = milp_wall
        milp_d["validation"] = validate_plan(case, milp.plan) if milp.plan else {
            "valid": False,
            "errors": ["empty_plan"],
            "used_t": None,
        }

        t1 = time.perf_counter()
        greedy = solve_greedy_quality(case, q)
        greedy_wall = time.perf_counter() - t1
        greedy_d = result_to_dict(greedy)
        greedy_d["wall_s"] = greedy_wall
        greedy_d["validation"] = validate_plan(case, greedy.plan) if greedy.plan else {
            "valid": False,
            "errors": ["empty_plan"],
            "used_t": None,
        }

        # expectation checks where provided
        passed = True
        exp_st = s.get("expected_status")
        exp_obj = s.get("expected_objective")
        if exp_st == "infeasible":
            passed = milp_d["status"] == "infeasible"
        elif exp_st in {"optimal", "feasible"}:
            passed = milp_d["status"] in {"optimal", "feasible"}
            if exp_obj is not None and milp_d["objective"] is not None:
                passed = passed and abs(milp_d["objective"] - float(exp_obj)) <= 1e-6
            elif exp_obj is not None:
                passed = False

        rows.append(
            {
                "scenario_id": s["scenario_id"],
                "artificial_enlargement": s.get("artificial_enlargement"),
                "scale_factor": s.get("scale_factor"),
                "n_orders": s.get("n_orders"),
                "size_change": s.get("note"),
                "resource_milp": milp_d,
                "greedy_quality": greedy_d,
                "expected_status": exp_st,
                "expected_objective": exp_obj,
                "passed_expected": passed,
            }
        )

    # ensure timeout/infeasible not hidden
    status_counts = {}
    for r in rows:
        for m in ("resource_milp", "greedy_quality"):
            st = r[m]["status"]
            status_counts[st] = status_counts.get(st, 0) + 1

    journal = {
        "scope": "I5-K-02 scaling checks",
        "set_id": payload.get("set_id"),
        "scenarios_sha256": sha,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "time_budget_s": BUDGET_S,
        "status_counts": status_counts,
        "all_passed": all(r["passed_expected"] for r in rows),
        "rows": rows,
        "notes": [
            "Artificial enlargements marked in each row.",
            "timeout and infeasible statuses preserved in journal and table.",
            "Production instances not included.",
        ],
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    JOURNAL.write_text(json.dumps(journal, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# I5-K-02 — Таблица времени и статусов масштабирования",
        "",
        f"- set: `{payload.get('set_id')}`",
        f"- scenarios_sha256: `{sha}`",
        f"- all_passed: `{journal['all_passed']}`",
        "",
        "| scenario | artificial | n_orders | method | status | objective | wall_s |",
        "|----------|------------|---------:|--------|--------|-----------|--------|",
    ]
    for r in rows:
        for method in ("resource_milp", "greedy_quality"):
            m = r[method]
            obj = m["objective"]
            obj_s = "null" if obj is None else f"{obj:.4f}"
            lines.append(
                f"| {r['scenario_id']} | {r['artificial_enlargement']} | {r['n_orders']} | "
                f"{method} | {m['status']} | {obj_s} | {m['wall_s']:.6f} |"
            )
    lines.extend(
        [
            "",
            "## Как меняется размер",
            "",
        ]
    )
    for r in rows:
        lines.append(f"- `{r['scenario_id']}` (×{r['scale_factor']}): {r['size_change']}")
    lines.extend(
        [
            "",
            f"## status_counts: `{json.dumps(status_counts, ensure_ascii=False)}`",
            "",
            "Timeout/infeasible не скрываются: см. статусы в таблице и журнале.",
            "",
        ]
    )
    TABLE.write_text("\n".join(lines), encoding="utf-8")

    print(
        json.dumps(
            {
                "all_passed": journal["all_passed"],
                "journal": str(JOURNAL),
                "table": str(TABLE),
                "status_counts": status_counts,
                "summary": [
                    {
                        "id": r["scenario_id"],
                        "milp": r["resource_milp"]["status"],
                        "obj": r["resource_milp"]["objective"],
                        "wall": round(r["resource_milp"]["wall_s"], 4),
                    }
                    for r in rows
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if journal["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
