# -*- coding: utf-8 -*-
"""I5-K single entry: scaling set → scaling runs → repeats → demo → warm-start block."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "data" / "processed" / "i5" / "i5_run_summary.json"


def _run(script: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(HERE / script)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return {
        "script": script,
        "returncode": proc.returncode,
        "ok": proc.returncode == 0,
        "stdout_tail": (proc.stdout or "")[-400:],
        "stderr_tail": (proc.stderr or "")[-400:],
    }


def main() -> int:
    steps = [
        _run("build_scaling_set.py"),
        _run("run_scaling.py"),
        _run("repeat_controls.py"),
        _run("demo_cli.py"),
        _run("check_demo_export.py"),
        _run("warm_start_highspy.py"),
        _run("train_start_model.py"),
        _run("run_warm_start_modes.py"),
    ]
    summary = {
        "scope": "I5-K full contour",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "all_ok": all(s["ok"] for s in steps),
        "steps": steps,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"all_ok": summary["all_ok"], "summary": str(OUT), "steps": [(s["script"], s["ok"]) for s in steps]}, ensure_ascii=False, indent=2))
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
