# -*- coding: utf-8 -*-
"""I5-K-06/07: clean demo run + export checks (incl. negative incomplete-plan test)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "iteration4"))
sys.path.insert(0, str(ROOT / "scripts" / "iteration5"))

from demo_cli import DEMO_ID, export_method, load_scenario  # noqa: E402
from resource_milp import validate_plan  # noqa: E402

DEMO_DIR = ROOT / "data" / "processed" / "i5" / "demo"
OUT = ROOT / "data" / "processed" / "i5" / "demo_export_check.json"


def _plan_ids(plan) -> list[str]:
    return [row.get("recipe_id") for row in (plan or [])]


def negative_incomplete_plan_check() -> dict:
    """Feed an incomplete plan and require rejection (no successful export_plan)."""
    scenario, _raw, _sha = load_scenario(DEMO_ID)
    case = scenario["case"]
    qmap = {
        (str(r["order_id"]), str(r["recipe_id"])): float(r["value"]) for r in scenario["q"]
    }
    # Only one of three orders assigned → incomplete / invalid for success path.
    incomplete = [{"order_id": "1", "recipe_id": "H"}]
    direct = validate_plan(case, incomplete)
    fake_res = SimpleNamespace(
        status="feasible",
        raw_solver_status=None,
        termination_reason=None,
        plan=incomplete,
        objective=0.8,
        bound=None,
        gap_abs=None,
        gap_rel=None,
        used_t=None,
        timings={},
        message="synthetic_incomplete",
    )
    exported = export_method(case, qmap, fake_res)
    rejected = (
        direct["valid"] is False
        and exported["export_plan"] is None
        and exported["status"] == "invalid_plan"
        and exported["objective"] is None
        and exported["validation"]["valid"] is False
        and exported.get("rejected_plan") == incomplete
    )
    return {
        "id": "reject_incomplete_plan",
        "passed": rejected,
        "direct_valid": direct["valid"],
        "direct_errors": direct.get("errors"),
        "export_status": exported.get("status"),
        "export_plan_is_none": exported.get("export_plan") is None,
    }


def markdown_checks(md_text: str, summary: dict) -> dict:
    need = [
        "data_mode:",
        "stocks:",
        f"milp: {summary.get('milp_status')}",
        f"obj={summary.get('milp_objective')}",
        f"greedy: {summary.get('greedy_status')}",
        f"obj={summary.get('greedy_objective')}",
        "plan:",
        "greedy plan:",
        "source_revision:",
    ]
    missing = [item for item in need if item not in md_text]
    # both plans must appear as text
    if str(summary.get("milp_plan")) not in md_text:
        missing.append("milp_plan_text")
    if str(summary.get("greedy_plan")) not in md_text:
        missing.append("greedy_plan_text")
    return {"id": "md_content", "passed": not missing, "missing": missing}


def main() -> int:
    checks: list[dict] = []

    # Negative test does not depend on CLI output.
    checks.append(negative_incomplete_plan_check())

    # Clean run into a fresh empty directory (not the committed sample paths).
    with tempfile.TemporaryDirectory(prefix="i5_demo_out_") as tmp:
        out_dir = Path(tmp)
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "iteration5" / "demo_cli.py"),
                "--out",
                str(out_dir),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        ok = proc.returncode == 0
        checks.append({"id": "cli_exit0", "passed": ok, "stdout": (proc.stdout or "")[-800:]})

        path = out_dir / "demo_result.json"
        md_path = out_dir / "demo_result.md"
        exists = path.exists() and md_path.exists()
        checks.append({"id": "export_exists", "passed": exists, "out": str(out_dir)})

        if exists:
            data = json.loads(path.read_text(encoding="utf-8"))
            s = data.get("summary", {})
            mode = data.get("data_mode", {})
            cons = data.get("constraints", {})
            checks.append({"id": "has_data_mode", "passed": bool(mode.get("kind"))})
            checks.append({"id": "has_constraints", "passed": cons.get("explicit_q_only") is True})
            checks.append(
                {
                    "id": "has_revision_and_env",
                    "passed": bool(data.get("source_revision")) and bool(data.get("environment", {}).get("numpy")),
                }
            )
            checks.append(
                {
                    "id": "milp_full_plan",
                    "passed": s.get("milp_valid") is True
                    and s.get("milp_status") == "optimal"
                    and abs((s.get("milp_objective") or -1) - 2.5) < 1e-8
                    and _plan_ids(s.get("milp_plan")) == ["H", "L", "L"],
                }
            )
            checks.append(
                {
                    "id": "greedy_full_plan",
                    "passed": s.get("greedy_valid") is True
                    and s.get("greedy_status") == "feasible"
                    and abs((s.get("greedy_objective") or -1) - 2.35) < 1e-8
                    and _plan_ids(s.get("greedy_plan")) == ["L", "L", "H"],
                }
            )
            checks.append(
                {
                    "id": "no_partial_as_full",
                    "passed": ((s.get("milp_plan") is None) or (s.get("milp_valid") is True))
                    and ((s.get("greedy_plan") is None) or (s.get("greedy_valid") is True)),
                }
            )
            md_text = md_path.read_text(encoding="utf-8")
            checks.append({"id": "md_export", "passed": len(md_text.strip()) > 0})
            checks.append(markdown_checks(md_text, s))

            # Refresh committed demo sample from the same successful run.
            DEMO_DIR.mkdir(parents=True, exist_ok=True)
            (DEMO_DIR / "demo_result.json").write_text(
                path.read_text(encoding="utf-8"), encoding="utf-8"
            )
            (DEMO_DIR / "demo_result.md").write_text(md_text, encoding="utf-8")

    all_passed = all(c["passed"] for c in checks)
    result = {
        "scope": "I5-K-06/07 demo clean run + export check",
        "all_passed": all_passed,
        "checks": checks,
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
