# -*- coding: utf-8 -*-
"""I5-K-01: build scaling scenario set from I4_reference_v1 base/deficit.

Artificial enlargements are explicitly marked. Production instances are NOT included
(no confirmed industrial stocks/permissions).
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "processed" / "i4" / "scenarios_v1.json"
OUT_DIR = ROOT / "data" / "processed" / "i5"
OUT = OUT_DIR / "scaling_scenarios_v1.json"
EXPECTED_SRC_SHA = "4d6b9ee09651c418987e40e94c1810365afbe91bdc52f063b59c16e11375b8c2"


def _load_src() -> dict:
    raw = SRC.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    sha = hashlib.sha256(raw).hexdigest()
    if sha != EXPECTED_SRC_SHA:
        norm = raw.replace(b"\r\n", b"\n")
        sha_n = hashlib.sha256(norm).hexdigest()
        if sha_n != EXPECTED_SRC_SHA:
            raise SystemExit(f"source scenarios hash mismatch: {sha}/{sha_n}")
        raw = norm
        sha = sha_n
    return json.loads(raw), sha


def _scale_scenario(base: dict, factor: int, *, scenario_id: str, artificial: bool, note: str) -> dict:
    """Replicate the 3-order pattern `factor` times; multiply stocks by factor."""
    case0 = base["case"]
    q0 = {(r["order_id"], r["recipe_id"]): float(r["value"]) for r in base["q"]}

    orders: dict = {}
    q_rows = []
    for k in range(1, factor + 1):
        for oid, meta in case0["orders"].items():
            new_oid = f"{oid}x{k}"
            orders[new_oid] = {
                "demand_t": float(meta["demand_t"]),
                "candidates": list(meta["candidates"]),
            }
            for rid in meta["candidates"]:
                q_rows.append(
                    {
                        "order_id": new_oid,
                        "recipe_id": rid,
                        "value": q0[(str(oid), str(rid))],
                    }
                )

    stocks = {c: float(v) * factor for c, v in case0["stocks"].items()}
    recipes = copy.deepcopy(case0["recipes"])

    return {
        "scenario_id": scenario_id,
        "origin": "I5-K-01 scaling set from I4_reference_v1",
        "source_scenario_id": base["scenario_id"],
        "scale_factor": factor,
        "n_orders": len(orders),
        "artificial_enlargement": artificial,
        "production_confirmed": False,
        "note": note,
        "q_version": base.get("q_version"),
        "case": {"orders": orders, "recipes": recipes, "stocks": stocks},
        "q": q_rows,
        "expected_status": base.get("expected_status"),
        # objective scales linearly with factor for the same relative assignment pattern
        "expected_objective": (
            None
            if base.get("expected_objective") is None
            else float(base["expected_objective"]) * factor
        ),
    }


def main() -> int:
    payload, src_sha = _load_src()
    by_id = {s["scenario_id"]: s for s in payload["scenarios"]}
    base = by_id["base"]
    deficit = by_id["deficit"]

    scenarios = [
        {
            **copy.deepcopy(base),
            "scenario_id": "edu_base_1x",
            "scale_factor": 1,
            "n_orders": 3,
            "artificial_enlargement": False,
            "production_confirmed": False,
            "note": "Educational reference instance (I4 base). Used as the single demo scenario.",
            "source_scenario_id": "base",
            "demo_scenario": True,
        },
        _scale_scenario(
            base,
            2,
            scenario_id="synth_base_2x",
            artificial=True,
            note="Artificial enlargement: 2 copies of base order triple; stocks x2.",
        ),
        _scale_scenario(
            base,
            4,
            scenario_id="synth_base_4x",
            artificial=True,
            note="Artificial enlargement: 4 copies of base order triple; stocks x4.",
        ),
        _scale_scenario(
            base,
            8,
            scenario_id="synth_base_8x",
            artificial=True,
            note="Artificial enlargement: 8 copies of base order triple; stocks x8.",
        ),
        _scale_scenario(
            deficit,
            2,
            scenario_id="synth_deficit_2x",
            artificial=True,
            note="Artificial enlargement of deficit pattern (expected infeasible); stocks x2 still short on B.",
        ),
    ]

    out = {
        "schema": 1,
        "set_id": "I5_scaling_v1",
        "source_scenarios_sha256": src_sha,
        "production_instances": {
            "included": False,
            "reason": "Confirmed industrial stocks/permissions/q not available; blocked per G3/I4-A-10.",
        },
        "demo_scenario_id": "edu_base_1x",
        "scenarios": scenarios,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(out, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    OUT.write_bytes(raw)
    print(
        json.dumps(
            {
                "out": str(OUT),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "n": len(scenarios),
                "demo": out["demo_scenario_id"],
                "ids": [s["scenario_id"] for s in scenarios],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
