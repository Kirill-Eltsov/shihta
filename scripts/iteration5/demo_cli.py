# -*- coding: utf-8 -*-
"""I5-K-03/04/05/08: minimal demonstration CLI.

Chain: scenario → solve (MILP + greedy) → independent validate/score → export.
Default scenario: edu_base_1x (single confirmed demo instance).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "iteration4"))

from resource_milp import (  # noqa: E402
    result_to_dict,
    score_plan,
    solve_greedy_quality,
    solve_resource_milp,
    validate_plan,
)

SCENARIOS = ROOT / "data" / "processed" / "i5" / "scaling_scenarios_v1.json"
DEFAULT_OUT = ROOT / "data" / "processed" / "i5" / "demo"
DEMO_ID = "edu_base_1x"

# Verified on control machine for freeze kit (I5-K-09/10).
VERIFIED_DEPS = {
    "python": "3.13.3",
    "numpy": "2.3.3",
    "scipy": "1.16.3",
}


def _q_map(q_rows):
    return {(str(r["order_id"]), str(r["recipe_id"])): float(r["value"]) for r in q_rows}


def git_revision() -> str | None:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=str(ROOT),
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
        )
        return out.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def env_versions() -> dict:
    versions = {
        "python": platform.python_version(),
        "platform": platform.platform(),
    }
    try:
        import numpy as np

        versions["numpy"] = np.__version__
    except Exception as exc:  # noqa: BLE001
        versions["numpy"] = f"unavailable:{type(exc).__name__}"
    try:
        import scipy

        versions["scipy"] = scipy.__version__
    except Exception as exc:  # noqa: BLE001
        versions["scipy"] = f"unavailable:{type(exc).__name__}"
    return versions


def load_scenario(scenario_id: str) -> tuple[dict, bytes, str]:
    raw = SCENARIOS.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    payload = json.loads(raw)
    for s in payload["scenarios"]:
        if s["scenario_id"] == scenario_id:
            return s, raw, sha
    raise SystemExit(f"scenario not found: {scenario_id}")


def export_method(case: dict, qmap: dict, res) -> dict:
    """Validate and prepare one method result; never export invalid plan as success."""
    d = result_to_dict(res)
    if res.plan:
        v = validate_plan(case, res.plan)
        indep_score = score_plan(case, res.plan, qmap) if v["valid"] else None
        if not v["valid"]:
            d["status"] = "invalid_plan"
            d["objective"] = None
            d["export_plan"] = None
            d["rejected_plan"] = res.plan
        else:
            d["export_plan"] = res.plan
            d["rejected_plan"] = None
    else:
        v = {"valid": False, "errors": ["empty_plan"], "used_t": None, "remaining_t": None}
        indep_score = None
        d["export_plan"] = None
        d["rejected_plan"] = None
    d["validation"] = v
    d["independent_score"] = indep_score
    return d


def run_demo(scenario_id: str, out_dir: Path, budget_s: float = 120.0) -> dict:
    scenario, _raw, sha = load_scenario(scenario_id)
    case, q_rows = scenario["case"], scenario["q"]
    qmap = _q_map(q_rows)

    milp = solve_resource_milp(case, q_rows, time_limit_s=budget_s)
    greedy = solve_greedy_quality(case, q_rows)

    exports = {
        "resource_milp": export_method(case, qmap, milp),
        "greedy_quality": export_method(case, qmap, greedy),
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    rev = git_revision()
    env = env_versions()
    bundle = {
        "demo_id": "I5_minimal_demo_v1",
        "chain": ["scenario", "calculation", "independent_validation", "export"],
        "scenario_id": scenario_id,
        "artificial_enlargement": scenario.get("artificial_enlargement"),
        "demo_scenario_recommended": DEMO_ID,
        "scenarios_sha256": sha,
        "source_revision": rev,
        "environment": env,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "data_mode": {
            "kind": "educational_reference" if not scenario.get("artificial_enlargement") else "artificial_enlargement",
            "production_confirmed": bool(scenario.get("production_confirmed")),
            "set_id": "I5_scaling_v1",
            "q_version": scenario.get("q_version"),
        },
        "constraints": {
            "one_recipe_per_order": True,
            "resource_balance": True,
            "explicit_q_only": True,
            "silent_q_fallback": False,
            "ml": False,
            "warm_start": False,
            "time_budget_s": budget_s,
            "stocks": case.get("stocks"),
        },
        "results": exports,
        "summary": {
            "milp_status": exports["resource_milp"]["status"],
            "milp_objective": exports["resource_milp"]["objective"],
            "milp_plan": exports["resource_milp"]["export_plan"],
            "milp_valid": exports["resource_milp"]["validation"]["valid"],
            "greedy_status": exports["greedy_quality"]["status"],
            "greedy_objective": exports["greedy_quality"]["objective"],
            "greedy_plan": exports["greedy_quality"]["export_plan"],
            "greedy_valid": exports["greedy_quality"]["validation"]["valid"],
        },
    }

    (out_dir / "demo_result.json").write_text(
        json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        f"# Demo export ({scenario_id})",
        "",
        f"- data_mode: {bundle['data_mode']['kind']}",
        f"- stocks: {bundle['constraints']['stocks']}",
        f"- milp: {bundle['summary']['milp_status']} obj={bundle['summary']['milp_objective']} "
        f"bound={exports['resource_milp'].get('bound')} valid={bundle['summary']['milp_valid']}",
        f"- plan: {bundle['summary']['milp_plan']}",
        f"- greedy: {bundle['summary']['greedy_status']} obj={bundle['summary']['greedy_objective']} "
        f"valid={bundle['summary']['greedy_valid']}",
        f"- greedy plan: {bundle['summary']['greedy_plan']}",
        f"- source_revision: {rev}",
        "",
    ]
    (out_dir / "demo_result.md").write_text("\n".join(lines), encoding="utf-8")
    return bundle


def demo_ok(bundle: dict) -> bool:
    s = bundle["summary"]
    milp_plan = s.get("milp_plan") or []
    greedy_plan = s.get("greedy_plan") or []
    milp_ids = [row.get("recipe_id") for row in milp_plan]
    greedy_ids = [row.get("recipe_id") for row in greedy_plan]
    return (
        s.get("milp_status") == "optimal"
        and abs((s.get("milp_objective") or -1) - 2.5) < 1e-8
        and s.get("milp_valid") is True
        and milp_ids == ["H", "L", "L"]
        and s.get("greedy_status") == "feasible"
        and abs((s.get("greedy_objective") or -1) - 2.35) < 1e-8
        and s.get("greedy_valid") is True
        and greedy_ids == ["L", "L", "H"]
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="I5 minimal demonstration CLI")
    p.add_argument("--scenario", default=DEMO_ID, help=f"default {DEMO_ID}")
    p.add_argument("--out", default=str(DEFAULT_OUT), help="export directory (use empty dir for clean run)")
    p.add_argument("--budget", type=float, default=120.0)
    args = p.parse_args(argv)

    bundle = run_demo(args.scenario, Path(args.out), budget_s=args.budget)
    ok = demo_ok(bundle) if args.scenario == DEMO_ID else True

    print(
        json.dumps(
            {
                "ok": ok if args.scenario == DEMO_ID else bundle["summary"]["milp_status"] is not None,
                "scenario": args.scenario,
                "out": args.out,
                "source_revision": bundle.get("source_revision"),
                "environment": bundle.get("environment"),
                "summary": bundle["summary"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if (ok if args.scenario == DEMO_ID else True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
