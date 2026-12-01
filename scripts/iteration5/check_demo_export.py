# -*- coding: utf-8 -*-
"""I5-K-06/07: clean demo run + export checks."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEMO_DIR = ROOT / "data" / "processed" / "i5" / "demo"
OUT = ROOT / "data" / "processed" / "i5" / "demo_export_check.json"


def main() -> int:
    # clean output dir files
    if DEMO_DIR.exists():
        for p in DEMO_DIR.glob("demo_result.*"):
            p.unlink()

    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "iteration5" / "demo_cli.py")],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    checks = []
    ok = proc.returncode == 0
    checks.append({"id": "cli_exit0", "passed": ok, "stdout": (proc.stdout or "")[-500:]})

    path = DEMO_DIR / "demo_result.json"
    exists = path.exists()
    checks.append({"id": "export_exists", "passed": exists})
    if exists:
        data = json.loads(path.read_text(encoding="utf-8"))
        s = data.get("summary", {})
        mode = data.get("data_mode", {})
        cons = data.get("constraints", {})
        checks.append({"id": "has_data_mode", "passed": bool(mode.get("kind"))})
        checks.append({"id": "has_constraints", "passed": cons.get("explicit_q_only") is True})
        checks.append(
            {
                "id": "milp_full_plan",
                "passed": s.get("milp_valid") is True
                and s.get("milp_status") == "optimal"
                and abs((s.get("milp_objective") or -1) - 2.5) < 1e-8
                and s.get("milp_plan") is not None,
            }
        )
        checks.append(
            {
                "id": "no_partial_as_full",
                "passed": (s.get("milp_plan") is None) or (s.get("milp_valid") is True),
            }
        )
        md = DEMO_DIR / "demo_result.md"
        checks.append({"id": "md_export", "passed": md.exists() and md.stat().st_size > 0})

    all_passed = all(c["passed"] for c in checks)
    result = {"scope": "I5-K-06/07 demo clean run + export check", "all_passed": all_passed, "checks": checks}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
