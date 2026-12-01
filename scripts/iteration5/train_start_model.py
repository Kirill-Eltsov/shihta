# -*- coding: utf-8 -*-
"""I5-K-12: train a simple model to propose a starting plan.

Labels = verified MILP assignments on synthetic/educational instances.
Features are available before search (q, demand, usages, stocks).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "iteration4"))

from resource_milp import solve_resource_milp, validate_plan  # noqa: E402

SCENARIOS = ROOT / "data" / "processed" / "i5" / "scaling_scenarios_v1.json"
OUT_MODEL = ROOT / "data" / "processed" / "i5" / "start_model.json"
OUT_REPORT = ROOT / "data" / "processed" / "i5" / "start_model_report.json"


def _features(case, oid, rid, qmap):
    demand = float(case["orders"][oid]["demand_t"])
    q = float(qmap[(oid, rid)])
    usage = case["recipes"][rid]["usage_t_per_t"]
    stocks = case["stocks"]
    # features available before search
    return [
        demand,
        q,
        float(usage.get("A", 0.0)),
        float(usage.get("B", 0.0)),
        float(usage.get("C", 0.0)),
        float(stocks.get("A", 0.0)),
        float(stocks.get("B", 0.0)),
        float(stocks.get("C", 0.0)),
        q * demand,
    ]


def _build_dataset(scenarios):
    X, y, meta = [], [], []
    for s in scenarios:
        case, q_rows = s["case"], s["q"]
        qmap = {(str(r["order_id"]), str(r["recipe_id"])): float(r["value"]) for r in q_rows}
        milp = solve_resource_milp(case, q_rows, time_limit_s=120.0)
        if milp.status not in {"optimal", "feasible"} or not milp.plan:
            continue
        if not validate_plan(case, milp.plan)["valid"]:
            continue
        chosen = {str(p["order_id"]): str(p["recipe_id"]) for p in milp.plan}
        for oid, meta_o in case["orders"].items():
            for rid in meta_o["candidates"]:
                X.append(_features(case, str(oid), str(rid), qmap))
                y.append(1.0 if chosen.get(str(oid)) == str(rid) else 0.0)
                meta.append({"scenario_id": s["scenario_id"], "order_id": str(oid), "recipe_id": str(rid)})
    return np.array(X, float), np.array(y, float), meta


def _fit_logreg(X, y, l2=1e-2, steps=800, lr=0.2):
    # standardize
    mu = X.mean(axis=0)
    sigma = X.std(axis=0)
    sigma[sigma < 1e-12] = 1.0
    Z = (X - mu) / sigma
    w = np.zeros(Z.shape[1])
    b = 0.0
    for _ in range(steps):
        logits = Z @ w + b
        # sigmoid
        p = 1.0 / (1.0 + np.exp(-np.clip(logits, -30, 30)))
        err = p - y
        gw = (Z.T @ err) / len(y) + l2 * w
        gb = float(err.mean())
        w -= lr * gw
        b -= lr * gb
    return {"mu": mu.tolist(), "sigma": sigma.tolist(), "w": w.tolist(), "b": float(b)}


def _score_rows(model, X):
    mu = np.array(model["mu"])
    sigma = np.array(model["sigma"])
    w = np.array(model["w"])
    Z = (X - mu) / sigma
    logits = Z @ w + model["b"]
    return 1.0 / (1.0 + np.exp(-np.clip(logits, -30, 30)))


def propose_plan(model, case, q_rows):
    qmap = {(str(r["order_id"]), str(r["recipe_id"])): float(r["value"]) for r in q_rows}
    plan = []
    details = []
    # greedy by model score with simple resource repair
    remaining = {c: float(v) for c, v in case["stocks"].items()}
    for oid, meta in case["orders"].items():
        cands = []
        for rid in meta["candidates"]:
            x = np.array([_features(case, str(oid), str(rid), qmap)])
            score = float(_score_rows(model, x)[0])
            cands.append((score, str(rid)))
        cands.sort(reverse=True)
        picked = None
        for score, rid in cands:
            demand = float(meta["demand_t"])
            ok = True
            trial = dict(remaining)
            for c, a in case["recipes"][rid]["usage_t_per_t"].items():
                need = demand * float(a)
                if trial.get(c, 0.0) + 1e-12 < need:
                    ok = False
                    break
                trial[c] -= need
            if ok:
                remaining = trial
                picked = rid
                details.append({"order_id": str(oid), "recipe_id": rid, "score": score})
                break
        if picked is None:
            # fallback highest score even if infeasible; validator will catch
            score, rid = cands[0]
            picked = rid
            details.append({"order_id": str(oid), "recipe_id": rid, "score": score, "forced": True})
        plan.append({"order_id": str(oid), "recipe_id": picked})
    return plan, details


def main() -> int:
    payload = json.loads(SCENARIOS.read_text(encoding="utf-8"))
    train_ids = {"synth_base_2x", "synth_base_4x", "synth_base_8x"}
    test_ids = {"edu_base_1x"}
    train_sc = [s for s in payload["scenarios"] if s["scenario_id"] in train_ids]
    test_sc = [s for s in payload["scenarios"] if s["scenario_id"] in test_ids]

    Xtr, ytr, _ = _build_dataset(train_sc)
    model = _fit_logreg(Xtr, ytr)
    # train accuracy
    ptr = _score_rows(model, Xtr)
    pred_tr = (ptr >= 0.5).astype(float)
    acc_tr = float((pred_tr == ytr).mean()) if len(ytr) else 0.0

    # propose on demo and validate
    demo = test_sc[0]
    plan, details = propose_plan(model, demo["case"], demo["q"])
    v = validate_plan(demo["case"], plan)
    milp = solve_resource_milp(demo["case"], demo["q"], time_limit_s=120.0)

    report = {
        "scope": "I5-K-12 start-plan ranking model",
        "labels": "verified MILP plans on synthetic scaling instances",
        "train_scenarios": sorted(train_ids),
        "test_scenarios": sorted(test_ids),
        "n_train_rows": int(len(ytr)),
        "train_positive_rate": float(ytr.mean()) if len(ytr) else None,
        "train_accuracy_threshold_0_5": acc_tr,
        "demo_proposal": {
            "plan": plan,
            "details": details,
            "valid": v["valid"],
            "errors": v.get("errors"),
            "milp_reference_plan": milp.plan,
            "milp_reference_objective": milp.objective,
            "match_milp": sorted((p["order_id"], p["recipe_id"]) for p in plan)
            == sorted((p["order_id"], p["recipe_id"]) for p in milp.plan),
        },
        "feasible_start_rate_demo": 1.0 if v["valid"] else 0.0,
    }
    OUT_MODEL.write_text(json.dumps({"model": model, "feature_names": [
        "demand", "q", "usage_A", "usage_B", "usage_C", "stock_A", "stock_B", "stock_C", "q_demand"
    ]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    OUT_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "model": str(OUT_MODEL),
        "report": str(OUT_REPORT),
        "valid_start": v["valid"],
        "match_milp": report["demo_proposal"]["match_milp"],
        "acc_tr": acc_tr,
    }, ensure_ascii=False, indent=2))
    return 0 if v["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
