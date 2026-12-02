#!/usr/bin/env python3
"""Plot descriptive turn-level output and manifest duration means."""
from __future__ import annotations

import json
from pathlib import Path
import statistics
import sys


PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "analysis" / "turns.json"
OUTPUT_DIR = PROJECT / "figures" / "results"
EXPECTED_METHODS = {"native": 24, "stateforge": 24}
METHOD_LABELS = {"native": "Native", "stateforge": "StateForge"}
COLORS = {"native": "#737373", "agent": "#0072B2", "stateforge": "#0072B2",
          "tracker": "#E69F00"}


def load_turn_rows(path: Path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("status") != "complete":
        raise ValueError(f"Turn data is not complete: {data.get('status')}")
    rows = [row for row in data.get("turns", [])
            if row.get("condition") == "drift"
            and row.get("method") in EXPECTED_METHODS]
    episodes = {method: set() for method in EXPECTED_METHODS}
    for row in rows:
        episodes[row["method"]].add(row["run_id"])
    if {method: len(ids) for method, ids in episodes.items()} != EXPECTED_METHODS:
        raise ValueError("Expected 24 drift episodes for each method")
    tasks = {row["case_id"] for row in rows}
    harnesses = {row["harness"] for row in rows}
    expected_pairs = {(task, harness) for task in tasks for harness in harnesses}
    if len(tasks) != 6 or len(harnesses) != 4:
        raise ValueError("Expected six tasks and four harnesses")
    for method in EXPECTED_METHODS:
        pairs = {(row["case_id"], row["harness"])
                 for row in rows if row["method"] == method}
        if pairs != expected_pairs:
            raise ValueError(f"Incomplete task × harness matrix for {method}")
        turns_by_run = {
            run_id: {row["turn"] for row in rows
                     if row["method"] == method and row["run_id"] == run_id}
            for run_id in episodes[method]
        }
        if any(turns != {1, 2, 3, 4} for turns in turns_by_run.values()):
            raise ValueError(f"Incomplete turn sequence for {method}")

    expected_turns = {(method, turn) for method in EXPECTED_METHODS for turn in range(1, 5)}
    for method, turn in expected_turns:
        group = [row for row in rows if row["method"] == method and row["turn"] == turn]
        if len(group) != EXPECTED_METHODS[method]:
            raise ValueError(f"Expected 24 {method} records for turn {turn}; found {len(group)}")
        fields = ["agent_output_tokens", "manifest_turn_seconds"]
        if method == "stateforge":
            fields.append("tracker_output_tokens")
        for row in group:
            for field in fields:
                if not isinstance(row.get(field), (int, float)):
                    raise ValueError(f"Missing {field}: {row.get('run_id')} turn {turn}")
    return data, rows


def aggregate(rows):
    means = []
    for method in EXPECTED_METHODS:
        for turn in range(1, 5):
            group = [row for row in rows
                     if row["method"] == method and row["turn"] == turn]
            result = {
                "method": method,
                "turn": turn,
                "episode_count": len(group),
                "mean_agent_output_tokens": statistics.fmean(
                    row["agent_output_tokens"] for row in group),
                "mean_manifest_turn_seconds": statistics.fmean(
                    row["manifest_turn_seconds"] for row in group),
            }
            if method == "stateforge":
                result["mean_tracker_output_tokens"] = statistics.fmean(
                    row["tracker_output_tokens"] for row in group)
            else:
                result["mean_tracker_output_tokens"] = None
            means.append(result)
    return means


def configure_matplotlib():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    available = {font.name for font in font_manager.fontManager.ttflist}
    if "Microsoft YaHei" not in available:
        raise RuntimeError("Microsoft YaHei is required for Chinese figure labels")
    latin = "Times New Roman" if "Times New Roman" in available else "DejaVu Sans"
    matplotlib.rcParams.update({
        "font.family": [latin, "Microsoft YaHei", "DejaVu Sans"],
        "font.size": 10.5,
        "axes.titlesize": 12,
        "axes.labelsize": 10.5,
        "xtick.labelsize": 10.5,
        "ytick.labelsize": 10.5,
        "legend.fontsize": 10,
        "axes.unicode_minus": False,
        "svg.fonttype": "none",
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
    })
    return plt


def draw(means, output_dir: Path):
    import numpy as np
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    plt = configure_matplotlib()
    turns = np.arange(1, 5, dtype=float)
    width = 0.32
    offsets = {"native": -width / 2, "stateforge": width / 2}
    lookup = {(row["method"], row["turn"]): row for row in means}
    fig, (output_ax, time_ax) = plt.subplots(1, 2, figsize=(7, 4.5))

    for method in ("native", "stateforge"):
        position = turns + offsets[method]
        agent = [lookup[(method, turn)]["mean_agent_output_tokens"] for turn in range(1, 5)]
        if method == "native":
            output_ax.bar(position, agent, width=width * 0.9,
                          color=COLORS["native"], zorder=3)
        else:
            tracker = [lookup[(method, turn)]["mean_tracker_output_tokens"]
                       for turn in range(1, 5)]
            output_ax.bar(position, agent, width=width * 0.9,
                          color=COLORS["agent"], zorder=3)
            output_ax.bar(position, tracker, width=width * 0.9, bottom=agent,
                          color=COLORS["tracker"], zorder=3)
        times = [lookup[(method, turn)]["mean_manifest_turn_seconds"]
                 for turn in range(1, 5)]
        time_ax.bar(position, times, width=width * 0.9,
                    color=COLORS[method], zorder=3)

    for ax in (output_ax, time_ax):
        ax.set_xticks(turns, [f"第{int(turn)}轮" for turn in turns])
        ax.grid(axis="y", color="#D9DDE1", linewidth=0.7, zorder=0)
        ax.set_axisbelow(True)

    output_ax.set_title("模型输出用量")
    output_ax.set_ylabel("每轮平均输出 tokens")
    time_ax.set_title("Manifest 轮次时长")
    time_ax.set_ylabel("每轮平均时长（秒）")

    legend = [
        Patch(facecolor=COLORS["native"], label="Native Agent"),
        Patch(facecolor=COLORS["agent"], label="StateForge Agent"),
        Patch(facecolor=COLORS["tracker"], label="StateForge Tracker"),
        Line2D([], [], color=COLORS["native"], marker="s", linestyle="None",
               markerfacecolor=COLORS["native"], label="Native 时长"),
        Line2D([], [], color=COLORS["agent"], marker="s", linestyle="None",
               markerfacecolor=COLORS["agent"], label="StateForge 时长"),
    ]
    fig.legend(handles=legend, loc="lower center", bbox_to_anchor=(0.5, 0.15),
               ncol=3, frameon=False)
    fig.suptitle("四个交互轮次的模型输出与运行时长", y=0.94)
    fig.text(0.5, 0.085, "描述均值：6项任务 × 4个harness，每方法每轮 n=24；无误差条。",
             ha="center", va="center", fontsize=10.2, color="#4A525A")
    fig.text(0.5, 0.035,
             "时长仅取 manifest_turn_seconds；Agent响应与Tracker调用累计耗时不作可加总的墙钟分解。",
             ha="center", va="center", fontsize=10, color="#4A525A")
    fig.subplots_adjust(left=0.11, right=0.98, top=0.83, bottom=0.34, wspace=0.32)

    output_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_dir / "turn_lifecycle.svg", format="svg")
    fig.savefig(output_dir / "turn_lifecycle.png", format="png", dpi=300)
    plt.close(fig)


def main():
    try:
        source, rows = load_turn_rows(SOURCE)
        means = aggregate(rows)
        draw(means, OUTPUT_DIR)
        source_data = {
            "status": "complete",
            "source": "analysis/turns.json",
            "scope": {
                "condition": "drift",
                "methods": ["native", "stateforge"],
                "tasks": 6,
                "harnesses": 4,
                "episodes_per_method": 24,
                "episodes_total": 48,
                "turns": [1, 2, 3, 4],
                "aggregation": "descriptive arithmetic mean across task × harness episodes; no error bars",
            },
            "timing_note": (
                "The plotted timing is manifest_turn_seconds only. Agent response and tracker call "
                "durations are cumulative request times and are not additive wall-clock components."
            ),
            "source_runs": [{
                "run_id": row["run_id"],
                "case_id": row["case_id"],
                "harness": row["harness"],
                "method": row["method"],
                "condition": row["condition"],
                "turn": row["turn"],
                "agent_output_tokens": row["agent_output_tokens"],
                "tracker_output_tokens": row["tracker_output_tokens"],
                "manifest_turn_seconds": row["manifest_turn_seconds"],
            } for row in sorted(rows, key=lambda item: (
                item["case_id"], item["harness"], item["method"], item["turn"]))],
            "means": means,
        }
        (OUTPUT_DIR / "turn_lifecycle.json").write_text(
            json.dumps(source_data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
    except (OSError, json.JSONDecodeError, ValueError, RuntimeError) as error:
        print(f"plot_turns: {error}", file=sys.stderr)
        return 2
    print(f"Wrote turn_lifecycle.png, .svg, and .json to {OUTPUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
