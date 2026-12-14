from __future__ import annotations

import csv
import hashlib
import itertools
import json
import math
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(OUT.parent))
from score_plan import score_plan
from validate_plan import validate_plan

I4 = "1596f7c42c015d2d1f54c8dbcec2b1edf7e1b55a"
I5 = "d8218795bcb2c4130f43d1f431fd168f432a7218"
A03 = "467b1a0267275f1b66a3ffaaac741152856702a1"
PREFIX = "I5-A-04_"
METHODS = ("resource_milp", "greedy_quality")
COLORS = ("#0072B2", "#D55E00")
LABELS = ("MILP", "Жадный метод")
STOCK_LEVELS = {
    "A": [0.99, 1.00, 1.39, 1.40, 1.79, 1.80, 1.81],
    "B": [0.80, 0.89, 0.90, 0.91],
    "C": [1.09, 1.10, 1.49, 1.50, 1.51],
}
RUN_FIELDS = (
    "series", "commit", "journal", "journal_sha256", "input_sha256", "scenario", "q_version",
    "n_orders", "artificial_enlargement", "method", "repetition", "status", "plan_saved",
    "independent_valid", "objective_logged", "objective_checked", "solver_bound",
    "solver_gap_abs", "solver_gap_rel", "reference_upper_bound", "reference_gap_abs",
    "reference_gap_rel", "time_s", "time_field",
)


def git_bytes(ref, path):
    return subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=ROOT)


def read_json(ref, path):
    raw = git_bytes(ref, path)
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def check(condition, context):
    if not condition:
        raise ValueError(context)


def close(first, second):
    return math.isclose(first, second, rel_tol=1e-9, abs_tol=1e-8)


def quality(scenario):
    return {(item["order_id"], item["recipe_id"]): item["value"] for item in scenario["q"]}


def enumerate_plans(case, q):
    orders = case["orders"]
    for recipes in itertools.product(*(order["candidates"] for order in orders.values())):
        plan = [dict(order_id=oid, recipe_id=rid) for oid, rid in zip(orders, recipes)]
        verdict = validate_plan(case, plan)
        score = score_plan(case, plan, q) if verdict["valid"] else None
        yield "/".join(recipes), verdict["valid"], score


def write_csv(name, fields, rows):
    with (OUT / f"{PREFIX}{name}.csv").open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def collect_runs():
    roots = ("data/processed/i4/", "data/processed/i5/")
    configs = (
        ("I4-K-10", I4, roots[0] + "scenarios_v1.json",
         roots[0] + "primary_series/series_journal.json", "external_wall_s"),
        ("I5-K-02", I5, roots[1] + "scaling_scenarios_v1.json",
         roots[1] + "scaling_journal.json", "wall_s"),
    )
    rows, inputs = [], {}
    for series, ref, input_path, journal_path, time_field in configs:
        scenarios, input_hash = read_json(ref, input_path)
        journal, journal_hash = read_json(ref, journal_path)
        check(input_hash == journal["scenarios_sha256"], input_path)
        inputs[series] = {s["scenario_id"]: s for s in scenarios["scenarios"]}
        start = len(rows)
        for group in journal["rows"]:
            sid = group["scenario_id"]
            scenario = inputs[series][sid]
            case, q = scenario["case"], quality(scenario)
            exact = None
            if len(case["orders"]) == 3:
                exact = max((f for _, valid, f in enumerate_plans(case, q) if valid), default=None)
            milp = group[METHODS[0]]
            milp_result = milp["primary"] if "repetitions" in milp else milp
            reference = exact if exact is not None else milp_result["bound"]
            for method in METHODS:
                block = group[method]
                reps = block.get("repetitions", [block])
                expected = [1, 2, 3, 4] if series == "I4-K-10" else [1]
                check(sorted(r.get("repetition", 1) for r in reps) == expected, (series, sid, method))
                for run in reps:
                    saved = bool(run["plan"])
                    valid = validate_plan(case, run["plan"])["valid"] if saved else None
                    check(bool(valid) == run["validation"]["valid"], (series, sid, method, run))
                    objective = score_plan(case, run["plan"], q) if valid else None
                    logged = run["objective"]
                    check((logged is None and objective is None) or close(logged, objective),
                          (sid, method, logged, objective))
                    bound = run["bound"]
                    absolute = relative = None
                    if objective is not None and reference is not None:
                        difference = reference - objective
                        check(difference >= 0 or close(reference, objective), (sid, method, difference))
                        absolute = 0.0 if close(reference, objective) else difference
                        relative = absolute / max(abs(objective), 1e-9)
                    if run["status"] == "optimal":
                        check(close(objective, bound) and close(bound, reference)
                              and close(run["gap_abs"], 0) and close(run["gap_rel"], 0), (series, sid))
                    check(math.isfinite(run[time_field]) and run[time_field] > 0, time_field)
                    rows.append(dict(zip(RUN_FIELDS, (
                        series, ref, journal_path, journal_hash, input_hash, sid, scenario["q_version"],
                        len(case["orders"]), scenario.get("artificial_enlargement", False), method,
                        run.get("repetition", 1), run["status"], int(saved), int(valid) if saved else None,
                        logged, objective, bound, run["gap_abs"], run["gap_rel"], reference,
                        absolute, relative, run[time_field], time_field,
                    ), strict=True)))
        series_rows = rows[start:]
        check(Counter(r["status"] for r in series_rows) == journal["status_counts"], journal_path)
        expected_total = (24, 16) if series == "I4-K-10" else (10, 8)
        check((len(series_rows), sum(bool(r["independent_valid"]) for r in series_rows)) == expected_total,
              (series, expected_total))

    repeats_path = roots[1] + "repeat_controls.json"
    repeats, digest = read_json(I5, repeats_path)
    for group in repeats["rows"]:
        sid = group["scenario_id"]
        scenario = inputs["I5-K-02"][sid]
        original = next(r for r in rows if r["series"] == "I5-K-02" and r["scenario"] == sid
                        and r["method"] == METHODS[0])
        check(group["reps"] == len(group["statuses"]) == len(group["objectives"]) == 3, sid)
        for i, (status, objective) in enumerate(zip(group["statuses"], group["objectives"]), 1):
            check(status == original["status"] and (objective == original["objective_logged"]
                  or close(objective, original["objective_logged"])), (sid, i))
            rows.append(dict(series="I5-K-03", commit=I5, journal=repeats_path, journal_sha256=digest,
                             scenario=sid, q_version=scenario["q_version"], n_orders=scenario["n_orders"],
                             artificial_enlargement=scenario["artificial_enlargement"], method=METHODS[0],
                             repetition=i, status=status, objective_logged=objective))
    check(len(rows) == 43, "Expected 24 + 10 + 9 runs")
    return rows, inputs["I4-K-10"]["base"]


def sensitivity(base):
    case, q = base["case"], quality(base)
    stock_rows = []
    for resource, levels in STOCK_LEVELS.items():
        for stock in levels:
            variant = {**case, "stocks": {**case["stocks"], resource: stock}}
            scores = {plan: f for plan, valid, f in enumerate_plans(variant, q) if valid}
            best = max(scores.values(), default=None)
            winners = " ".join(plan for plan, f in scores.items() if close(f, best))
            stock_rows.append(dict(resource=resource, stock_t=stock, assignments=8,
                                   feasible=len(scores), objective=best, best_plans=winners))
    source = "alexey/iteration5/I5-A-03_q_scenarios.csv"
    q_rows = list(csv.DictReader(git_bytes(A03, source).decode("utf-8-sig").splitlines()))
    scenario_ids = list(dict.fromkeys(r["scenario_id"] for r in q_rows))
    for sid in scenario_ids:
        group = [row for row in q_rows if row["scenario_id"] == sid]
        check(len(group) == 8 and len({row["assignment"] for row in group}) == 8, sid)
        qs = {key: float(group[0][f"q_{key[0]}_{key[1]}"]) for key in q}
        check(all(float(row[f"q_{key[0]}_{key[1]}"]) == qs[key] for row in group for key in q), sid)
        recalculated = {plan: (valid, f) for plan, valid, f in enumerate_plans(case, qs)}
        best = max(f for valid, f in recalculated.values() if valid)
        for row in group:
            valid, f = recalculated[row["assignment"]]
            check(int(valid) == int(row["feasible"]), (sid, row["assignment"]))
            recorded = row["objective_score_t"]
            check((f is None and recorded == "") or close(f, float(recorded)), (sid, row["assignment"]))
            check(int(valid and close(f, best)) == int(row["optimal"]), (sid, row["assignment"]))
    check(len(q_rows) == 48, source)
    return stock_rows, q_rows


def finish(fig, filename):
    fig.savefig(OUT / f"{PREFIX}{filename}.png", dpi=300, facecolor="white")
    plt.close(fig)


def figure(title, subtitle, width=10.2, height=5.0):
    fig = plt.figure(figsize=(width, height), layout="constrained")
    fig.suptitle(f"{title}\n{subtitle}", fontsize=15, fontweight="bold")
    return fig


def data_groups(rows, series):
    selected = [r for r in rows if r["series"] == series]
    ids = list(dict.fromkeys(r["scenario"] for r in selected))
    groups = {(sid, method): [r for r in selected if r["scenario"] == sid and r["method"] == method]
              for sid in ids for method in METHODS}
    return ids, groups


def plot_runs(rows):
    sources = ("I4-K-10", "I5-K-02")
    titles = ("Первичная серия I4", "Масштабирование I5")
    names = dict(base="База", deficit="Дефицит", changed_q="Изменённые q", edu_base_1x="3",
                 synth_base_2x="6", synth_base_4x="12", synth_base_8x="24",
                 synth_deficit_2x="6\nдефицит")
    charts = [
        ("feasibility", "Допустимые планы", "Проверенные планы / все запуски с доступным журналом",
         "Доля допустимых, %", None),
        ("objectives", "Значения целевой функции", "Медиана по допустимым планам внутри сценария",
         "Цель, баллы·т", "objective_checked"),
        ("gap", "Разрыв до опорной верхней границы", "Граница из перебора или MILP того же сценария",
         "Относительный разрыв, %", "reference_gap_rel"),
        ("timing", "Зарегистрированное время запуска", "Медиана и размах I4, отдельный замер I5",
         "Время, мс", "time_s"),
    ]
    for filename, title, subtitle, ylabel, field in charts:
        fig = figure(title, subtitle, width=11.8)
        axes = fig.subplots(1, 2)
        for ax, series, panel_title in zip(axes, sources, titles):
            ids, groups = data_groups(rows, series)
            for method_index, (method, color, label) in enumerate(zip(METHODS, COLORS, LABELS)):
                first = True
                for index, sid in enumerate(ids):
                    group = groups[sid, method]
                    x = index + (-.14 if method_index == 0 else .14)
                    if field is None:
                        n = sum(bool(r["independent_valid"]) for r in group)
                        value = 100 * n / len(group)
                        ax.bar(x, value, width=.25, color=color, label=label if first else None)
                        ax.annotate(f"{n}/{len(group)}", (x, value), xytext=(0, 4),
                                    textcoords="offset points", ha="center", fontsize=8)
                    else:
                        multiplier = 1000 if field == "time_s" else 100 if field == "reference_gap_rel" else 1
                        values = [r[field] * multiplier for r in group if r[field] is not None]
                        if not values:
                            ax.plot(x, .06, marker="x", color="#555555",
                                    transform=ax.get_xaxis_transform(), linestyle="none")
                            continue
                        middle = statistics.median(values)
                        spread = [[middle - min(values)], [max(values) - middle]]
                        ax.errorbar(x, middle, yerr=spread if field == "time_s" and len(values) > 1 else None,
                                    marker="o" if method_index == 0 else "s", color=color, capsize=4,
                                    linestyle="none", label=label if first else None)
                    first = False
            ax.set_title(panel_title)
            ax.set_xticks(range(len(ids)), [names[sid] for sid in ids])
            ax.set_xlabel("Сценарий" if series == sources[0] else "Число заказов")
            ax.set_ylabel(ylabel)
            ax.set_xlim(-.5, len(ids) - .5)
            if field is None:
                ax.set_ylim(0, 130)
                ax.set_yticks(range(0, 101, 20))
            elif field == "time_s":
                if series == sources[1]:
                    ax.set_yscale("log")
                    ax.set_yticks([.1, 1], labels=["0,1", "1"])
                else:
                    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.0f}"))
            else:
                ax.set_ylim(bottom=-.04 * ax.get_ylim()[1] if filename == "gap" else 0)
            if filename in {"objectives", "gap"}:
                ax.plot([], [], marker="x", color="#555555", linestyle="none", label="Нет значения")
            ax.legend(loc="upper right" if field is None else "best",
                      ncol=2 if field is None else 1, frameon=False)
        finish(fig, filename)


def plot_sensitivity(stock_rows, q_rows):
    fig = figure("Чувствительность к запасам", "Отдельные уровни при изменении одного ресурса", width=11.5, height=6.0)
    axes = fig.subplots(2, 3, sharey="row")
    for index, resource in enumerate(STOCK_LEVELS):
        rows = [row for row in stock_rows if row["resource"] == resource]
        levels = [row["stock_t"] for row in rows]
        x = list(range(len(levels)))
        top, bottom = axes[:, index]
        top.plot(x, [row["feasible"] for row in rows], "o", color=COLORS[0])
        top.set_title(f"Ресурс {resource}")
        top.set_ylim(-.4, 8.3)
        top.yaxis.set_major_locator(MaxNLocator(integer=True))
        scores = [row["objective"] for row in rows]
        bottom.plot(x, scores, "s", color=COLORS[1])
        bottom.set_ylim(2.43, 2.77)
        for i, score in enumerate(scores):
            if score is None:
                bottom.plot(i, .09, "x", color="#555555", transform=bottom.get_xaxis_transform())
        for ax in (top, bottom):
            ax.set_xticks(x, [f"{level:.2f}".replace(".", ",") for level in levels], rotation=35)
        bottom.set_xlabel("Запас, т")
    axes[0, 0].set_ylabel("Допустимых из восьми")
    axes[1, 0].set_ylabel("Максимум, баллы·т")
    axes[1, 0].plot([], [], "x", color="#555555", label="Нет плана")
    axes[1, 0].legend(loc="upper left", frameon=False)
    finish(fig, "stock")

    fig = figure("Чувствительность к оценкам q", "Три допустимых плана при постоянных запасах", width=10.5)
    ax = fig.subplots()
    ids = list(dict.fromkeys(r["scenario_id"] for r in q_rows))
    x = range(len(ids))
    labels = ["Исходные q", "q(1, H)\n0,81", "q(1, H)\n0,80", "q(1, H)\n0,79",
              "q(1, H)\n0,10", "q(2, L)\n0,60"]
    for i, (plan, marker, color) in enumerate(zip(("H/L/L", "L/H/L", "L/L/H"),
                                                 ("o", "s", "^"), (*COLORS, "#009E73"))):
        group = {r["scenario_id"]: r for r in q_rows if r["assignment"] == plan}
        positions = [j + (i - 1) * .14 for j in x]
        values = [float(group[sid]["objective_score_t"]) for sid in ids]
        ax.scatter(positions, values, marker=marker, color=color, label=plan, zorder=3)
        for j, sid in enumerate(ids):
            if group[sid]["optimal"] == "1":
                ax.scatter(positions[j], values[j], marker="o", s=125, facecolors="none",
                           edgecolors="#333333", linewidths=1, zorder=2)
    ax.scatter([], [], s=110, facecolors="none", edgecolors="#333333", label="Максимум сценария")
    ax.set_xticks(list(x), labels)
    ax.set_ylim(1.57, 2.62)
    ax.set_ylabel("Цель, баллы·т")
    ax.set_xlabel("Изменение относительно исходных q")
    ax.legend(loc="lower left", frameon=False, ncol=2)
    finish(fig, "q")


def main():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11, "axes.spines.top": False,
        "axes.spines.right": False, "axes.grid": True, "axes.grid.axis": "y",
        "grid.color": "#D8DEE4", "grid.linewidth": .65, "axes.axisbelow": True,
    })
    plt.rcParams["axes.formatter.use_locale"] = False
    rows, base = collect_runs()
    stock, q = sensitivity(base)
    write_csv("runs", RUN_FIELDS, rows)
    write_csv("stocks", stock[0].keys(), stock)
    write_csv("q", q[0].keys(), q)
    plot_runs(rows)
    plot_sensitivity(stock, q)
    print(f"Runs: {len(rows)}; stock levels: {len(stock)}; q assignments: {len(q)}")


if __name__ == "__main__":
    main()
