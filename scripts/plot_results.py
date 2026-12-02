#!/usr/bin/env python3
"""Create StateForge result figures from the saved episode summaries.

Default mode is deliberately strict: it writes formal figures only when the
complete 60-run matrix is present, every run is completed, and each grade is
valid.  --preview writes only to ccfa-workfiles/result-preview and labels every
figure as incomplete.  It is an inspection path, never a substitute for the
formal matrix.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys


PROJECT = Path(__file__).resolve().parents[1]
EPISODES_PATH = PROJECT / "analysis" / "episodes.json"
TRANSITIONS_PATH = PROJECT / "analysis" / "state_transitions.json"
FORMAL_DIR = PROJECT / "figures" / "results"
PREVIEW_DIR = PROJECT / "ccfa-workfiles" / "result-preview"
EXPECTED_RUNS = 60
HARNESSES = ("pi", "openclaw", "dsh", "claude")
HARNESS_LABELS = {
    "pi": "Pi",
    "openclaw": "OpenClaw",
    "dsh": "DSH",
    "claude": "Claude Code",
}
HARNESS_SHORT_LABELS = {
    "pi": "Pi",
    "openclaw": "OpenClaw",
    "dsh": "DSH",
    "claude": "Claude",
}
ALL_CASES = ("orders_export", "release_manifest", "config_router",
             "event_ledger", "ticket_router", "stock_report")
VALIDATION_CASES = ("config_router", "event_ledger", "ticket_router",
                    "stock_report")
VALIDATION_LABELS = {
    "config_router": "配置路由",
    "event_ledger": "事件账本",
    "ticket_router": "工单路由",
    "stock_report": "库存报告",
}
CASE_TOTALS = {
    "orders_export": 7,
    "release_manifest": 8,
    "config_router": 6,
    "event_ledger": 5,
    "ticket_router": 8,
    "stock_report": 8,
}

# Protocol-v1 diagnostics are archived outside results/. The study summary
# contains only the common final protocol, including in partial previews.
PREVIEW_SCORE_EXCLUSIONS = {}

METHOD_LABELS = {"native": "Native", "stateforge": "StateForge",
                 "recap": "Recap"}
METHOD_COLORS = {"native": "#737373", "stateforge": "#0072B2",
                 "recap": "#009E73"}
COMPONENT_COLORS = {"agent_native": "#737373",
                    "agent_stateforge": "#0072B2",
                    "tracker": "#E69F00"}
ORDER_CONDITION_ORDER = ("clean", "nodrift", "native_drift",
                         "stateforge_drift", "recap_drift")
ORDER_CONDITION_LABELS = {
    "clean": "Native clean",
    "nodrift": "Native no-drift",
    "native_drift": "Native drift",
    "stateforge_drift": "StateForge drift",
    "recap_drift": "Recap drift",
}
ORDER_CONDITION_SHORT_LABELS = {
    "clean": "Clean",
    "nodrift": "No-drift",
    "native_drift": "Native\ndrift",
    "stateforge_drift": "SF\ndrift",
    "recap_drift": "Recap\ndrift",
}
ORDER_CONDITION_COLORS = {
    "clean": "#A6A6A6",
    "nodrift": "#737373",
    "native_drift": "#0072B2",
    "stateforge_drift": "#D55E00",
    "recap_drift": "#009E73",
}
TASK_MARKERS = {"config_router": "o", "event_ledger": "s",
                "ticket_router": "^", "stock_report": "D"}
HARNESS_MARKERS = {"pi": "o", "openclaw": "s", "dsh": "^", "claude": "D"}


class PlotDataError(ValueError):
    """Raised when supplied result data cannot support an honest figure."""


def load_json(path: Path):
    if not path.is_file():
        raise FileNotFoundError(f"Required result file is missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def is_recap(row: dict) -> bool:
    method = str(row.get("method", "")).lower()
    condition = str(row.get("condition", "")).lower()
    run_id = str(row.get("run_id", "")).lower()
    return method == "recap" or condition in {"recap", "recap_drift"} or "recap" in run_id


def canonical_key(row: dict):
    case_id = row.get("case_id")
    harness = row.get("harness")
    method = "recap" if is_recap(row) else str(row.get("method", "")).lower()
    condition = ("recap" if method == "recap"
                 else str(row.get("condition", "")).lower())
    return case_id, harness, method, condition


def expected_keys():
    expected = set()
    for case_id in ALL_CASES:
        for harness in HARNESSES:
            for method in ("native", "stateforge"):
                expected.add((case_id, harness, method, "drift"))
    for harness in HARNESSES:
        expected.add(("orders_export", harness, "native", "clean"))
        expected.add(("orders_export", harness, "native", "nodrift"))
        expected.add(("orders_export", harness, "recap", "recap"))
    return expected


def grade_parts(row: dict, *, strict_case_total: bool = True):
    passed = row.get("passed")
    total = row.get("total")
    if passed is None and total is None:
        return None
    if passed is None or total is None:
        raise PlotDataError(f"Incomplete grade fields for {row.get('run_id')}")
    try:
        passed, total = int(passed), int(total)
    except (TypeError, ValueError) as error:
        raise PlotDataError(f"Non-integer grade for {row.get('run_id')}") from error
    if total <= 0 or passed < 0 or passed > total:
        raise PlotDataError(f"Invalid passed/total grade for {row.get('run_id')}: {passed}/{total}")
    expected_total = CASE_TOTALS.get(row.get("case_id"))
    if strict_case_total and expected_total is not None and total != expected_total:
        raise PlotDataError(
            f"Unexpected grade denominator for {row.get('run_id')}: "
            f"{total}, expected {expected_total}"
        )
    complete = passed == total
    if row.get("complete") is not None and bool(row["complete"]) != complete:
        raise PlotDataError(f"Grade complete flag conflicts with passed/total for {row.get('run_id')}")
    return {"passed": passed, "total": total, "complete": complete,
            "score": passed / total}


def inspect_matrix(rows: list[dict]):
    if not isinstance(rows, list):
        raise PlotDataError("episodes.json must contain a JSON array")
    run_ids = [row.get("run_id") for row in rows if isinstance(row, dict)]
    duplicate_run_ids = sorted(run_id for run_id, n in Counter(run_ids).items()
                               if run_id and n > 1)
    counts = Counter()
    unknown = []
    by_key = defaultdict(list)
    for row in rows:
        if not isinstance(row, dict):
            raise PlotDataError("Each episode record must be a JSON object")
        key = canonical_key(row)
        if row.get("case_id") not in ALL_CASES:
            unknown.append({"run_id": row.get("run_id"), "key": list(key)})
            continue
        if row.get("harness") not in HARNESSES:
            unknown.append({"run_id": row.get("run_id"), "key": list(key)})
            continue
        by_key[key].append(row)
        counts[key] += 1
        # Validate any grade that exists, including a grade on a running row.
        grade_parts(row)
    expected = expected_keys()
    duplicates = {key: count for key, count in counts.items() if count > 1}
    missing = sorted(expected - set(counts))
    unexpected = sorted(set(counts) - expected)
    completed = sum(row.get("status") == "completed" for row in rows
                    if isinstance(row, dict))
    graded_completed = sum(
        row.get("status") == "completed" and grade_parts(row) is not None
        for row in rows if isinstance(row, dict)
    )
    problems = []
    if len(rows) != EXPECTED_RUNS:
        problems.append(f"found {len(rows)} episode records, expected {EXPECTED_RUNS}")
    if duplicate_run_ids:
        problems.append("duplicate run_id values: " + ", ".join(duplicate_run_ids))
    if duplicates:
        problems.append("duplicate condition keys: " + repr(duplicates))
    if unexpected:
        problems.append("unexpected condition keys: " + repr(unexpected))
    if missing:
        problems.append(f"{len(missing)} expected condition keys missing")
    for key in sorted(expected):
        items = by_key.get(key, [])
        if len(items) == 1:
            row = items[0]
            if row.get("status") != "completed":
                problems.append(f"{row.get('run_id')} status={row.get('status')!r}, expected completed")
            if grade_parts(row) is None:
                problems.append(f"{row.get('run_id')} has no final grade")
    return {
        "by_key": by_key,
        "expected_keys": expected,
        "missing": missing,
        "duplicates": duplicates,
        "unexpected": unexpected,
        "unknown_records": unknown,
        "completed_runs": completed,
        "graded_completed_runs": graded_completed,
        "incomplete_count": max(0, EXPECTED_RUNS - completed),
        "problems": problems,
        "ready": not problems,
    }


def grade_cell(row, case_id: str, *, preview: bool):
    if preview and case_id in PREVIEW_SCORE_EXCLUSIONS:
        return None, "复评中"
    if row is None:
        return None, "未到齐"
    if row.get("status") != "completed":
        return None, "运行中"
    grade = grade_parts(row)
    if grade is None:
        return None, "待评分"
    return grade, None


def role_output_tokens(row: dict, role: str):
    calls = row.get(f"{role}_calls")
    value = row.get(f"{role}_output_tokens")
    usage_calls = row.get(f"{role}_usage_reported_calls")
    if calls is None:
        return None
    if calls == 0:
        return 0  # A recorded zero calls means this role was absent by design.
    if value is None or usage_calls != calls:
        return None
    try:
        value = int(value)
    except (TypeError, ValueError):
        return None
    if value < 0:
        raise PlotDataError(f"Negative {role}_output_tokens for {row.get('run_id')}")
    return value


def total_output_tokens(row: dict):
    if row.get("status") != "completed":
        return None
    parts = [role_output_tokens(row, role) for role in ("agent", "tracker", "recap")]
    if any(value is None for value in parts):
        return None
    return sum(parts)


def total_model_calls(row: dict):
    if row.get("status") != "completed":
        return None
    values = [row.get(f"{role}_calls") for role in ("agent", "tracker", "recap")]
    if any(value is None for value in values):
        return None
    return sum(int(value) for value in values)


def episode_seconds(row: dict):
    if row.get("status") != "completed" or row.get("seconds") is None:
        return None
    value = float(row["seconds"])
    if value < 0 or not math.isfinite(value):
        raise PlotDataError(f"Invalid elapsed seconds for {row.get('run_id')}")
    return value


def task_label(task: str):
    return VALIDATION_LABELS.get(task, task)


def configure_matplotlib():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    font_names = {font.name for font in font_manager.fontManager.ttflist}
    cjk = next((name for name in ("Microsoft YaHei", "Noto Sans CJK SC", "SimHei", "SimSun", "WenQuanYi Micro Hei") if name in font_names), None)
    if cjk is None:
        raise PlotDataError("A Chinese font is required: Microsoft YaHei, Noto Sans CJK SC, SimHei, SimSun, or WenQuanYi Micro Hei")
    if "Times New Roman" not in font_names and "DejaVu Sans" not in font_names:
        raise PlotDataError("Times New Roman or DejaVu Sans is required for Latin labels")
    matplotlib.rcParams.update({
        "font.family": ["Times New Roman" if "Times New Roman" in font_names else "DejaVu Sans", cjk, "DejaVu Sans"],
        "font.size": 11.2,
        "axes.titlesize": 13,
        "axes.labelsize": 11.5,
        "xtick.labelsize": 11,
        "ytick.labelsize": 11,
        "legend.fontsize": 10.5,
        "figure.titlesize": 13,
        "axes.unicode_minus": False,
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.facecolor": "white",
        "figure.facecolor": "white",
    })
    return plt


def preview_label(scope: dict):
    return (f"预览｜未完整：{scope['completed_runs']}/{EXPECTED_RUNS} 个 run 已完成，"
            f"{scope['incomplete_count']} 个 run 未完成或尚未到齐")


def stamp_preview(fig, label: str):
    fig.text(0.5, 0.52, "预览｜未完整", ha="center", va="center",
             fontsize=28, color="#B23A48", alpha=0.12, weight="bold",
             rotation=22, zorder=20)
    fig.text(0.5, 0.995, label, ha="center", va="top",
             fontsize=11.5, color="#9C2F3A", weight="bold")


def save_figure(fig, output_dir: Path, stem: str, *, preview: bool):
    output_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_dir / f"{stem}.svg", format="svg")
    fig.savefig(output_dir / f"{stem}.png", format="png", dpi=300,
                facecolor="white")


def build_validation_heatmaps(rows, matrix, output_dir, *, preview, scope, plt):
    import numpy as np

    fig, axes = plt.subplots(1, 2, figsize=(7, 4.8), constrained_layout=False)
    cmap = plt.get_cmap("YlGnBu").copy()
    cmap.set_bad("#E9ECEF")
    for ax, method in zip(axes, ("native", "stateforge")):
        values = np.full((len(VALIDATION_CASES), len(HARNESSES)), np.nan)
        labels = {}
        for i, case_id in enumerate(VALIDATION_CASES):
            for j, harness in enumerate(HARNESSES):
                key = (case_id, harness, method, "drift")
                candidates = matrix["by_key"].get(key, [])
                row = candidates[0] if len(candidates) == 1 else None
                grade, reason = grade_cell(row, case_id, preview=preview)
                if grade is None:
                    labels[(i, j)] = reason or "未完成"
                else:
                    values[i, j] = grade["score"]
                    labels[(i, j)] = f"{grade['passed']}/{grade['total']}"
        image = ax.imshow(np.ma.masked_invalid(values), vmin=0, vmax=1,
                          cmap=cmap, aspect="auto")
        ax.set_title(METHOD_LABELS[method])
        ax.set_xticks(range(len(HARNESSES)),
                      [HARNESS_SHORT_LABELS[h] for h in HARNESSES])
        ax.set_yticks(range(len(VALIDATION_CASES)),
                      [VALIDATION_LABELS[c] for c in VALIDATION_CASES])
        ax.set_xlabel("Harness")
        if ax is axes[0]:
            ax.set_ylabel("独立验证任务")
        else:
            ax.tick_params(axis="y", which="both", labelleft=False, left=False,
                           labelright=False, right=False, length=0)
            ax.yaxis.set_ticks_position("none")
            ax.spines["left"].set_visible(False)
        ax.set_xticks(np.arange(-.5, len(HARNESSES), 1), minor=True)
        ax.set_yticks(np.arange(-.5, len(VALIDATION_CASES), 1), minor=True)
        ax.grid(which="minor", color="white", linewidth=1.6)
        ax.tick_params(which="minor", bottom=False, left=False)
        for i in range(len(VALIDATION_CASES)):
            for j in range(len(HARNESSES)):
                text = labels[(i, j)]
                color = "#24313A" if values[i, j] < 0.78 or math.isnan(values[i, j]) else "#FFFFFF"
                ax.text(j, i, text, ha="center", va="center", color=color,
                        fontsize=10.8, weight="bold" if not math.isnan(values[i, j]) else "normal")
    fig.subplots_adjust(left=0.16, right=0.85, top=0.79, bottom=0.19,
                        wspace=0.34)
    cax = fig.add_axes([0.895, 0.25, 0.025, 0.50])
    cbar = fig.colorbar(image, cax=cax)
    cbar.set_label("通过比例（格内为 passed/total）")
    cbar.ax.tick_params(labelsize=10.5)
    fig.text(0.50, 0.075, "灰格：未完成、缺少 grade 或预览排除",
             ha="center", va="center", fontsize=10.5, color="#4A525A")
    fig.suptitle("独立验证任务：最终业务检查通过比例",
                 y=0.91 if preview else 0.95)
    if preview:
        stamp_preview(fig, preview_label(scope))
    save_figure(fig, output_dir, "validation_completion_heatmaps",
                preview=preview)
    plt.close(fig)


def task_marker_handles(Line2D):
    return [
        Line2D([], [], marker=TASK_MARKERS[case], linestyle="None",
               markerfacecolor="white", markeredgecolor="#30343B",
               markersize=6.5, label=VALIDATION_LABELS[case])
        for case in VALIDATION_CASES
    ]


def build_validation_tokens(rows, output_dir, *, preview, scope, plt):
    import numpy as np
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from matplotlib.ticker import FuncFormatter

    fig, ax = plt.subplots(figsize=(7, 4.7), constrained_layout=False)
    x = np.arange(len(HARNESSES), dtype=float)
    width = 0.32
    offsets = {"native": -width / 2, "stateforge": width / 2}
    task_jitter = np.linspace(-0.085, 0.085, len(VALIDATION_CASES))
    max_y = 0.0
    for h_idx, harness in enumerate(HARNESSES):
        for method in ("native", "stateforge"):
            position = x[h_idx] + offsets[method]
            points = []
            for case_id in VALIDATION_CASES:
                key = (case_id, harness, method, "drift")
                candidates = matrix_lookup(rows, key)
                row = candidates
                if row is None or row.get("status") != "completed":
                    continue
                agent = role_output_tokens(row, "agent")
                tracker = role_output_tokens(row, "tracker")
                if agent is None or tracker is None:
                    continue
                points.append((case_id, agent, tracker))
            if not points:
                ax.text(position, 0.045, "未到齐",
                        transform=ax.get_xaxis_transform(),
                        ha="center", va="bottom", rotation=90,
                        fontsize=10.5, color="#777777")
                continue
            agent_mean = float(np.mean([p[1] for p in points]))
            tracker_mean = float(np.mean([p[2] for p in points]))
            agent_color = (COMPONENT_COLORS["agent_native"] if method == "native"
                           else COMPONENT_COLORS["agent_stateforge"])
            ax.bar(position, agent_mean, width=width * 0.92,
                   color=agent_color, edgecolor="white", linewidth=0.6,
                   zorder=2)
            if tracker_mean > 0:
                ax.bar(position, tracker_mean, bottom=agent_mean,
                       width=width * 0.92, color=COMPONENT_COLORS["tracker"],
                       edgecolor="white", linewidth=0.6, zorder=2)
            total_mean = agent_mean + tracker_mean
            max_y = max(max_y, total_mean,
                        max(agent + tracker for _, agent, tracker in points))
            for case_id, agent, tracker in points:
                index = VALIDATION_CASES.index(case_id)
                ax.scatter(position + task_jitter[index], agent + tracker,
                           marker=TASK_MARKERS[case_id], s=42,
                           facecolor="white", edgecolor="#252A30",
                           linewidth=1.0, zorder=4)
    ax.set_xticks(x, [HARNESS_SHORT_LABELS[h] for h in HARNESSES])
    ax.set_ylabel("每个验证任务的总输出 tokens")
    average_scope = "可用验证任务" if preview else "四个验证任务"
    ax.set_xlabel(f"{average_scope}等权平均；点为单个任务")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v/1000:.0f}k" if v >= 1000 else f"{v:.0f}"))
    ax.set_ylim(0, max(1, max_y * 1.25))
    ax.grid(axis="y", color="#D9DDE1", linewidth=0.7, zorder=0)
    component_handles = [
        Patch(facecolor=COMPONENT_COLORS["agent_native"], label="Agent / Native"),
        Patch(facecolor=COMPONENT_COLORS["agent_stateforge"], label="Agent / StateForge"),
        Patch(facecolor=COMPONENT_COLORS["tracker"], label="Tracker / StateForge"),
    ]
    handles = component_handles + task_marker_handles(Line2D)
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.035),
               ncol=4, frameon=False)
    fig.subplots_adjust(left=0.16, right=0.90, top=0.80, bottom=0.27)
    fig.suptitle("独立验证任务：模型输出用量",
                 y=0.91 if preview else 0.95)
    if preview:
        stamp_preview(fig, preview_label(scope))
    save_figure(fig, output_dir, "validation_output_tokens",
                preview=preview)
    plt.close(fig)


def matrix_lookup(rows, key):
    matches = [row for row in rows if canonical_key(row) == key]
    return matches[0] if len(matches) == 1 else None


def build_validation_calls_time(rows, output_dir, *, preview, scope, plt):
    import numpy as np
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    fig, axes = plt.subplots(1, 2, figsize=(7, 4.4), constrained_layout=False)
    x = np.arange(len(HARNESSES), dtype=float)
    width = 0.32
    offsets = {"native": -width / 2, "stateforge": width / 2}
    values_by_panel = (
        ("calls", "模型请求数（Agent + tracker + recap）", total_model_calls),
        ("minutes", "Episode 时间（分钟）",
         lambda row: (episode_seconds(row) / 60) if episode_seconds(row) is not None else None),
    )
    for ax, (metric, ylabel, getter) in zip(axes, values_by_panel):
        ymax = 0.0
        for h_idx, harness in enumerate(HARNESSES):
            for method in ("native", "stateforge"):
                position = x[h_idx] + offsets[method]
                points = []
                for case_id in VALIDATION_CASES:
                    row = matrix_lookup(rows, (case_id, harness, method, "drift"))
                    if row is None or row.get("status") != "completed":
                        continue
                    value = getter(row)
                    if value is None:
                        continue
                    points.append((case_id, float(value)))
                if not points:
                    ax.text(position, 0.045, "未到齐",
                            transform=ax.get_xaxis_transform(),
                            ha="center", va="bottom", rotation=90,
                            fontsize=10.5, color="#777777")
                    continue
                average = float(np.mean([v for _, v in points]))
                ymax = max(ymax, average, max(v for _, v in points))
                color = METHOD_COLORS[method]
                ax.bar(position, average, width=width * 0.92,
                       color=color, edgecolor="white", linewidth=0.6, zorder=2)
                for case_id, value in points:
                    case_jitter = (VALIDATION_CASES.index(case_id) - 1.5) * 0.07
                    ax.scatter(position + case_jitter, value,
                               marker=TASK_MARKERS[case_id], s=40,
                               facecolor="white", edgecolor="#252A30",
                               linewidth=1.0, zorder=4)
        ax.set_xticks(x, [HARNESS_SHORT_LABELS[h] for h in HARNESSES])
        ax.set_ylabel(ylabel)
        average_scope = "可用验证任务" if preview else "四个验证任务"
        ax.set_xlabel(f"{average_scope}等权平均；点为单个任务")
        ax.grid(axis="y", color="#D9DDE1", linewidth=0.7, zorder=0)
        ax.set_ylim(bottom=0, top=max(1.0, ymax * 1.3))
    method_handles = [Patch(facecolor=METHOD_COLORS[m], label=METHOD_LABELS[m])
                      for m in ("native", "stateforge")]
    fig.legend(handles=method_handles + task_marker_handles(Line2D),
               loc="lower center", bbox_to_anchor=(0.5, 0.03), ncol=3,
               frameon=False)
    fig.subplots_adjust(left=0.16, right=0.90, top=0.80, bottom=0.27,
                        wspace=0.38)
    fig.suptitle("独立验证任务：请求数与运行时间",
                 y=0.91 if preview else 0.95)
    if preview:
        stamp_preview(fig, preview_label(scope))
    save_figure(fig, output_dir, "validation_calls_and_time",
                preview=preview)
    plt.close(fig)


def order_condition(row):
    method = "recap" if is_recap(row) else str(row.get("method", "")).lower()
    condition = str(row.get("condition", "")).lower()
    if method == "recap":
        return "recap_drift"
    if method == "native" and condition in ("clean", "nodrift"):
        return condition
    if method == "native" and condition == "drift":
        return "native_drift"
    if method == "stateforge" and condition == "drift":
        return "stateforge_drift"
    return None


def build_orders_conditions(rows, output_dir, *, preview, scope, plt):
    import numpy as np
    from matplotlib.lines import Line2D
    from matplotlib.ticker import PercentFormatter

    fig, axes = plt.subplots(1, 2, figsize=(7, 4.5), constrained_layout=False)
    x = np.arange(len(ORDER_CONDITION_ORDER), dtype=float)
    grouped = {key: [] for key in ORDER_CONDITION_ORDER}
    for row in rows:
        if row.get("case_id") == "orders_export" and order_condition(row):
            grouped[order_condition(row)].append(row)
    # Left: output token use. Zero is not plotted on a logarithmic axis.
    ax = axes[0]
    output_max = 0.0
    output_min = math.inf
    for index, condition in enumerate(ORDER_CONDITION_ORDER):
        points = []
        for row in grouped[condition]:
            total = total_output_tokens(row)
            if row.get("status") == "completed" and total is not None and total > 0:
                points.append((row.get("harness"), total))
        if points:
            average = float(np.mean([value for _, value in points]))
            output_max = max(output_max, average)
            output_min = min(output_min, min(value for _, value in points))
            ax.bar(index, average, width=0.62,
                   color=ORDER_CONDITION_COLORS[condition],
                   edgecolor="white", linewidth=0.7, zorder=2)
            for harness, value in points:
                marker = HARNESS_MARKERS.get(harness, "o")
                jitter = (HARNESSES.index(harness) - 1.5) * 0.10 if harness in HARNESSES else 0
                ax.scatter(index + jitter, value, marker=marker, s=42,
                           facecolor="white", edgecolor="#252A30",
                           linewidth=0.9, zorder=4)
        else:
            ax.text(index, 0.5, "未到齐", ha="center", va="center",
                    rotation=90, fontsize=10.5, color="#777777",
                    transform=ax.get_xaxis_transform())
    if output_max > 0:
        ax.set_yscale("log")
        ax.set_ylim(bottom=max(1, output_min / 1.6), top=output_max * 2.3)
    ax.set_xticks(x, [ORDER_CONDITION_SHORT_LABELS[c]
                      for c in ORDER_CONDITION_ORDER])
    ax.set_ylabel("总输出 tokens（对数轴）")
    ax.set_title("每个条件的 Agent + tracker + recap 输出")
    ax.grid(axis="y", which="both", color="#D9DDE1", linewidth=0.65, zorder=0)

    # Right: fraction of completed episode grades that satisfy every check.
    ax = axes[1]
    for index, condition in enumerate(ORDER_CONDITION_ORDER):
        points = []
        for row in grouped[condition]:
            if row.get("status") != "completed":
                continue
            grade, _ = grade_cell(row, "orders_export", preview=preview)
            if grade is not None:
                points.append((row.get("harness"), float(grade["complete"])))
        if points:
            rate = float(np.mean([value for _, value in points]))
            ax.bar(index, rate, width=0.62,
                   color=ORDER_CONDITION_COLORS[condition],
                   edgecolor="white", linewidth=0.7, zorder=2)
            for harness, value in points:
                marker = HARNESS_MARKERS.get(harness, "o")
                jitter = (HARNESSES.index(harness) - 1.5) * 0.10 if harness in HARNESSES else 0
                ax.scatter(index + jitter, value, marker=marker, s=42,
                           facecolor="white", edgecolor="#252A30",
                           linewidth=0.9, zorder=4)
        else:
            ax.text(index, 0.5, "未到齐", ha="center", va="center",
                    rotation=90, fontsize=10.5, color="#777777",
                    transform=ax.get_xaxis_transform())
    ax.set_xticks(x, [ORDER_CONDITION_SHORT_LABELS[c]
                      for c in ORDER_CONDITION_ORDER])
    ax.set_ylim(-0.03, 1.13)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set_ylabel("Episode 完整完成率")
    ax.set_title("全部业务检查通过的 run 比例")
    ax.grid(axis="y", color="#D9DDE1", linewidth=0.65, zorder=0)
    handles = [
        Line2D([], [], marker=HARNESS_MARKERS[h], linestyle="None",
               markerfacecolor="white", markeredgecolor="#252A30",
               markersize=6.5, label=HARNESS_SHORT_LABELS[h])
        for h in HARNESSES
    ]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.02),
               ncol=4, frameon=False)
    fig.subplots_adjust(left=0.10, right=0.98, top=0.80, bottom=0.29,
                        wspace=0.32)
    fig.suptitle("orders_export：五种提示条件的用量与完整完成率",
                 y=0.91 if preview else 0.95)
    fig.text(0.5, 0.15, "Clean / No-drift 为 Native；SF = StateForge；点为单个 harness",
             ha="center", va="center", fontsize=10.5, color="#4A525A")
    if preview:
        stamp_preview(fig, preview_label(scope))
    save_figure(fig, output_dir, "orders_five_conditions",
                preview=preview)
    plt.close(fig)


def matrix_lookup(rows, key):
    matches = [row for row in rows if canonical_key(row) == key]
    return matches[0] if len(matches) == 1 else None


def state_transition_summary(transitions):
    grouped = defaultdict(lambda: Counter())
    for row in transitions:
        key = (row.get("case_id"), row.get("harness"), row.get("turn"))
        for field in ("accepted", "requirements_replaced", "requirements_removed",
                      "derived_dependency_invalidations", "other_invalidations",
                      "pending_review", "observed_checked", "rejected_annotations",
                      "rejected_quotation", "unsupported_active_support_refs"):
            value = row.get(field)
            if value is None:
                continue
            grouped[key][field] += int(value) if field != "accepted" else int(bool(value))
        grouped[key]["updates"] += 1
    return [
        {"case_id": key[0], "harness": key[1], "turn": key[2],
         **dict(counts)}
        for key, counts in sorted(grouped.items(), key=lambda item: str(item[0]))
    ]


def raw_auxiliary_usage(rows):
    """Read tracker/recap usage metadata only; never copy response or reasoning text."""
    records = []
    missing_sources = []
    for row in rows:
        run_id = row.get("run_id")
        if not isinstance(run_id, str) or Path(run_id).name != run_id:
            continue
        expected_calls = int(row.get("tracker_calls") or 0) + int(row.get("recap_calls") or 0)
        if expected_calls == 0:
            continue
        if row.get("status") != "completed":
            missing_sources.append({"run_id": run_id, "reason": "run not completed"})
            continue
        event_path = PROJECT / "results" / run_id / "events.jsonl"
        if not event_path.is_file():
            missing_sources.append({"run_id": run_id, "reason": "events.jsonl missing"})
            continue
        matching_calls = 0
        for line_number, line in enumerate(event_path.read_text(encoding="utf-8").splitlines(), 1):
            event = json.loads(line)
            kind = event.get("kind")
            if kind not in ("tracker_call", "recap_call"):
                continue
            usage = (event.get("response") or {}).get("usage") or {}
            completion_details = usage.get("completion_tokens_details") or {}
            prompt_details = usage.get("prompt_tokens_details") or {}
            matching_calls += 1
            records.append({
                "run_id": run_id,
                "harness": row.get("harness"),
                "role": "tracker" if kind == "tracker_call" else "recap",
                "turn": event.get("turn"),
                "source": {"path": f"project/results/{run_id}/events.jsonl",
                           "line": line_number, "kind": kind},
                "input_tokens": usage.get("prompt_tokens", usage.get("input_tokens")),
                "completion_tokens": usage.get("completion_tokens", usage.get("output_tokens")),
                "reasoning_tokens_subset": completion_details.get("reasoning_tokens"),
                "cached_input_tokens_subset": prompt_details.get(
                    "cached_tokens", usage.get("cache_read_input_tokens")),
            })
        if matching_calls != expected_calls:
            missing_sources.append({
                "run_id": run_id,
                "reason": "auxiliary usage-event count differs from episode summary",
                "summary_calls": expected_calls,
                "raw_calls": matching_calls,
            })
    aggregates = {}
    for role in ("tracker", "recap"):
        subset = [row for row in records if row["role"] == role]
        aggregates[role] = {
            "calls_with_raw_events": len(subset),
            "input_tokens_reported": sum(row["input_tokens"] for row in subset
                                         if row["input_tokens"] is not None),
            "input_usage_calls_reported": sum(row["input_tokens"] is not None for row in subset),
            "completion_tokens_reported": sum(row["completion_tokens"] for row in subset
                                              if row["completion_tokens"] is not None),
            "completion_usage_calls_reported": sum(row["completion_tokens"] is not None for row in subset),
            "reasoning_tokens_subset_reported": sum(row["reasoning_tokens_subset"] for row in subset
                                                    if row["reasoning_tokens_subset"] is not None),
            "reasoning_usage_calls_reported": sum(row["reasoning_tokens_subset"] is not None for row in subset),
        }
    return {"calls": records, "aggregates": aggregates, "source_warnings": missing_sources}


def build_plot_data(rows, transitions, matrix, *, preview, scope):
    normalized_runs = []
    for row in rows:
        key = canonical_key(row)
        grade, reason = grade_cell(row, row.get("case_id", ""), preview=preview)
        normalized_runs.append({
            "run_id": row.get("run_id"),
            "case_id": row.get("case_id"),
            "harness": row.get("harness"),
            "method": key[2],
            "condition": key[3],
            "status": row.get("status"),
            "grade": grade,
            "grade_suppressed_reason": reason,
            "agent_calls": row.get("agent_calls"),
            "tracker_calls": row.get("tracker_calls"),
            "recap_calls": row.get("recap_calls"),
            "total_model_calls": total_model_calls(row),
            "seconds": episode_seconds(row),
            "agent_input_tokens": row.get("agent_input_tokens"),
            "agent_max_input_tokens": row.get("agent_max_input_tokens"),
            "agent_output_tokens": row.get("agent_output_tokens"),
            "agent_cached_tokens": row.get("agent_cached_tokens"),
            "tracker_input_tokens": row.get("tracker_input_tokens"),
            "tracker_max_input_tokens": row.get("tracker_max_input_tokens"),
            "tracker_output_tokens": row.get("tracker_output_tokens"),
            "tracker_cached_tokens": row.get("tracker_cached_tokens"),
            "recap_output_tokens": row.get("recap_output_tokens"),
            "total_output_tokens": total_output_tokens(row),
        })
    return {
        "status": "preview_incomplete" if preview else "complete_matrix",
        "scope": {
            "expected_runs": EXPECTED_RUNS,
            "records_present": scope["record_count"],
            "completed_runs": scope["completed_runs"],
            "graded_completed_runs": scope["graded_completed_runs"],
            "missing_conditions": [list(key) for key in scope["missing"]],
            "score_exclusions": PREVIEW_SCORE_EXCLUSIONS if preview else {},
        },
        "source_files": [
            "project/analysis/episodes.json",
            "project/analysis/state_transitions.json",
            "project/results/<run_id>/events.jsonl (auxiliary usage metadata only)",
        ],
        "metric_definitions": {
            "validation_score": "passed / total for each completed validation run; missing grades remain null",
            "validation_output_tokens": "agent_output_tokens + tracker_output_tokens; no tracker calls is a known zero tracker segment",
            "model_calls": "agent_calls + tracker_calls + recap_calls",
            "episode_time": "episodes.json seconds",
            "input_token_note": "Usage totals accumulate across requests; max_input_tokens is a separate per-request maximum, not a single context length.",
            "orders_output_tokens": "agent_output_tokens + tracker_output_tokens + recap_output_tokens",
            "orders_complete_rate": "mean of final complete flag (all checks pass), not mean item score",
            "state_transition_counts": "structural operation counts; not correctness errors",
            "reasoning_usage_note": "Raw reasoning_tokens counts are included only as usage metadata, are a subset of completion_tokens, and no reasoning text is copied.",
        },
        "runs": normalized_runs,
        "state_transitions": state_transition_summary(transitions),
        "raw_auxiliary_usage_metadata": raw_auxiliary_usage(rows),
    }


def validate_transition_file(transitions):
    if not isinstance(transitions, list):
        raise PlotDataError("state_transitions.json must contain a JSON array")
    for row in transitions:
        if not isinstance(row, dict):
            raise PlotDataError("Each state transition summary must be a JSON object")


def report_matrix_problems(matrix):
    print(f"Found {matrix['record_count']}/{EXPECTED_RUNS} episode records; "
          f"{matrix['completed_runs']} are completed and "
          f"{matrix['graded_completed_runs']} have final grades.")
    for problem in matrix["problems"][:25]:
        print(f" - {problem}")
    if len(matrix["problems"]) > 25:
        print(f" - ... and {len(matrix['problems']) - 25} more")


def prepare_matrix(rows):
    result = inspect_matrix(rows)
    result["record_count"] = len(rows)
    result["missing_count"] = len(result["missing"])
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true",
                        help="Write clearly watermarked incomplete previews only under ccfa-workfiles/result-preview")
    args = parser.parse_args(argv)
    try:
        rows = load_json(EPISODES_PATH)
        transitions = load_json(TRANSITIONS_PATH)
        validate_transition_file(transitions)
        matrix = prepare_matrix(rows)
        if not args.preview and not matrix["ready"]:
            print("Formal figure export blocked: the 60-run matrix is not complete or valid.")
            report_matrix_problems(matrix)
            print("No formal figures were written. Use --preview for an explicitly incomplete preview.")
            return 2
        if not args.preview and len(rows) != EXPECTED_RUNS:
            print(f"Formal figure export blocked: expected exactly {EXPECTED_RUNS} episode records.")
            return 2
        output_dir = PREVIEW_DIR if args.preview else FORMAL_DIR
        # Import only after the formal-data gate has passed.
        plt = configure_matplotlib()
        build_validation_heatmaps(rows, matrix, output_dir, preview=args.preview,
                                  scope=matrix, plt=plt)
        build_validation_tokens(rows, output_dir, preview=args.preview,
                                scope=matrix, plt=plt)
        build_validation_calls_time(rows, output_dir, preview=args.preview,
                                    scope=matrix, plt=plt)
        build_orders_conditions(rows, output_dir, preview=args.preview,
                                scope=matrix, plt=plt)
        plot_data = build_plot_data(rows, transitions, matrix,
                                    preview=args.preview, scope=matrix)
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "plot_data.json").write_text(
            json.dumps(plot_data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        print(f"Wrote four SVG/300-dpi PNG figure pairs and plot_data.json to {output_dir}")
        print(f"Runs completed: {matrix['completed_runs']}/{EXPECTED_RUNS}; "
              f"records: {matrix['record_count']}/{EXPECTED_RUNS}")
        if args.preview:
            print("Preview only; no files were written under figures/results.")
        return 0
    except (FileNotFoundError, json.JSONDecodeError, PlotDataError, OSError) as error:
        print(f"plot_results: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
