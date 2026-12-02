#!/usr/bin/env python3
"""Generate the three StateForge method figures as editable SVG and sharp PNG."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)

INK = "#1D3557"
BLUE = "#2F6690"
TEAL = "#2A9D8F"
ORANGE = "#D97745"
MUTED = "#596579"
PALE_BLUE = "#EAF2F8"
PALE_TEAL = "#E7F4F1"
PALE_ORANGE = "#FFF1E8"
PALE_GRAY = "#F3F5F7"
WHITE = "#FFFFFF"
FONT = "Times New Roman, Microsoft YaHei, SimSun, Noto Sans SC, sans-serif"


def tag(name: str) -> str:
    return f"{{{SVG}}}{name}"


class Figure:
    def __init__(self, name: str, width: int, height: int, description: str):
        self.name = name
        self.width = width
        self.height = height
        self.root = ET.Element(tag("svg"), {
            "width": "160mm", "height": f"{height / width * 160:.2f}mm",
            "viewBox": f"0 0 {width} {height}", "version": "1.1",
            "role": "img", "aria-labelledby": f"{name}-title {name}-desc",
        })
        title = ET.SubElement(self.root, tag("title"), {"id": f"{name}-title"})
        title.text = name.replace("-", " ")
        desc = ET.SubElement(self.root, tag("desc"), {"id": f"{name}-desc"})
        desc.text = description
        defs = ET.SubElement(self.root, tag("defs"))
        for color_id, color in (("blue", BLUE), ("teal", TEAL), ("orange", ORANGE), ("muted", MUTED)):
            marker = ET.SubElement(defs, tag("marker"), {
                "id": f"{name}-arrow-{color_id}", "markerWidth": "10", "markerHeight": "8",
                "refX": "8.5", "refY": "4", "orient": "auto", "markerUnits": "strokeWidth",
            })
            ET.SubElement(marker, tag("path"), {
                "d": "M0,0 L9,4 L0,8 z", "fill": color,
            })
        self.layer = ET.SubElement(self.root, tag("g"), {"id": f"{name}-content"})
        ET.SubElement(self.layer, tag("rect"), {
            "x": "0", "y": "0", "width": str(width), "height": str(height), "fill": WHITE,
        })

    def group(self, ident: str, parent=None):
        return ET.SubElement(parent or self.layer, tag("g"), {"id": ident})

    def rect(self, group, x, y, w, h, *, fill=WHITE, stroke=INK, sw=2.5,
             rx=8, dash=None):
        attrs = {
            "x": str(x), "y": str(y), "width": str(w), "height": str(h),
            "rx": str(rx), "fill": fill, "stroke": stroke, "stroke-width": str(sw),
        }
        if dash:
            attrs["stroke-dasharray"] = dash
        return ET.SubElement(group, tag("rect"), attrs)

    def text(self, group, x, y, value, *, size=30, fill=INK, anchor="middle",
             weight="400", baseline="middle", italic=False):
        attrs = {
            "x": str(x), "y": str(y), "font-family": FONT,
            "font-size": str(size), "font-weight": str(weight), "fill": fill,
            "text-anchor": anchor, "dominant-baseline": baseline,
        }
        if italic:
            attrs["font-style"] = "italic"
        node = ET.SubElement(group, tag("text"), attrs)
        node.text = value
        return node

    def lines(self, group, x, y, values, *, size=29, fill=INK, anchor="middle",
              weight="400", gap=None):
        if isinstance(values, str):
            values = [values]
        gap = gap or round(size * 1.34)
        start = y - (len(values) - 1) * gap / 2
        node = ET.SubElement(group, tag("text"), {
            "x": str(x), "y": str(start), "font-family": FONT,
            "font-size": str(size), "font-weight": str(weight), "fill": fill,
            "text-anchor": anchor, "dominant-baseline": "middle",
        })
        for index, value in enumerate(values):
            span = ET.SubElement(node, tag("tspan"), {
                "x": str(x), "dy": "0" if index == 0 else str(gap),
            })
            span.text = value
        return node

    def path(self, group, d, *, color=BLUE, sw=4, arrow=True, dash=None):
        attrs = {
            "d": d, "fill": "none", "stroke": color,
            "stroke-width": str(sw), "stroke-linecap": "round",
            "stroke-linejoin": "round",
        }
        if arrow:
            key = {BLUE: "blue", TEAL: "teal", ORANGE: "orange", MUTED: "muted"}[color]
            attrs["marker-end"] = f"url(#{self.name}-arrow-{key})"
        if dash:
            attrs["stroke-dasharray"] = dash
        return ET.SubElement(group, tag("path"), attrs)

    def circle(self, group, x, y, r, *, fill=WHITE, stroke=BLUE, sw=3):
        return ET.SubElement(group, tag("circle"), {
            "cx": str(x), "cy": str(y), "r": str(r), "fill": fill,
            "stroke": stroke, "stroke-width": str(sw),
        })

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        ET.indent(self.root, space="  ")
        data = ET.tostring(self.root, encoding="utf-8", xml_declaration=True)
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_bytes(data)
        temp.replace(path)


def module(fig: Figure, ident, x, y, w, h, heading, body, *,
           accent=BLUE, tint=PALE_BLUE, heading_size=33, body_size=28):
    g = fig.group(ident)
    fig.rect(g, x, y, w, h, fill=tint, stroke=accent, sw=2.5, rx=8)
    fig.text(g, x + w / 2, y + 33, heading, size=heading_size, weight="700", fill=INK)
    fig.lines(g, x + w / 2, y + h / 2 + 22, body, size=body_size, gap=body_size * 1.35)
    return g


def make_overview(out: Path):
    f = Figure(
        "stateforge-overview", 1600, 900,
        "一轮用户输入和公开事件经过一次 tracker 抽取、确定性版本更新与请求边界注入后，进入原生 agent 工具循环；隐藏验收位于离线侧。",
    )
    g = f.group("overview-connectors")
    # Main request path
    f.path(g, "M270 325 L300 325", color=BLUE)
    f.path(g, "M485 325 L520 325", color=BLUE)
    f.path(g, "M885 325 L920 325", color=TEAL)
    f.path(g, "M1120 325 L1165 325", color=TEAL)
    f.path(g, "M1335 325 L1380 325", color=BLUE)
    # Public tool observations become evidence available on the next user turn.
    f.path(g, "M1555 380 L1575 400 L1575 585 L150 585 L150 445", color=ORANGE, sw=3.5)
    f.text(g, 820, 620, "可见工具返回 → 下一轮公开事件", size=28, fill=ORANGE, weight="600")
    # Native transcript and offline acceptance are separate from the request-state path.
    f.path(g, "M1250 410 L1250 490", color=MUTED, sw=2.5, arrow=True)
    f.path(g, "M1440 410 L1440 490", color=MUTED, sw=2.5, arrow=True)
    f.path(g, "M1555 380 L1590 400 L1590 742 L1555 742", color=ORANGE, sw=2.5, arrow=True, dash="8 8")

    module(f, "turn-inputs", 45, 220, 225, 225, "本轮输入",
           ["用户消息 uₜ", "此前状态 Sₜ₋₁", "新增事件 Eₜ"],
           accent=BLUE, tint=PALE_BLUE, body_size=28)
    module(f, "tracker-delta", 300, 240, 185, 170, "Tracker",
           ["同一 LLM", "增量 Δₜ", "逐字证据"],
           accent=BLUE, tint=WHITE, heading_size=32, body_size=28)
    # Apply block exposes the three distinct state families and invalidation review.
    g = f.group("deterministic-apply")
    f.rect(g, 520, 160, 365, 300, fill=PALE_TEAL, stroke=TEAL, sw=3, rx=8)
    f.text(g, 702, 198, "确定性 Apply", size=34, weight="700")
    f.text(g, 702, 234, "事务校验 · 版本推进", size=28, fill=MUTED)
    for y, fill, accent, label in (
        (257, PALE_BLUE, BLUE, "R  用户要求"),
        (302, PALE_TEAL, TEAL, "D  计划 · supports"),
        (347, PALE_ORANGE, ORANGE, "O  观察 · 事件证据"),
    ):
        f.rect(g, 545, y, 315, 36, fill=fill, stroke=accent, sw=1.7, rx=4)
        f.text(g, 702, y + 18, label, size=28, weight="600")
    f.text(g, 702, 412, "失效传播 → 待复查", size=28, fill=ORANGE, weight="600")
    module(f, "request-local-state", 920, 240, 200, 170, "状态视图",
           ["渲染 Sₜ", "仅改请求副本", "不写回历史"],
           accent=TEAL, tint=PALE_TEAL, heading_size=31, body_size=28)
    module(f, "native-agent", 1165, 240, 170, 170, "原生 Agent",
           ["会话", "工具循环"],
           accent=TEAL, tint=WHITE, heading_size=30, body_size=28)
    module(f, "native-tools", 1380, 240, 175, 170, "工具 / 仓库",
           ["原生执行", "公开返回"],
           accent=BLUE, tint=PALE_BLUE, heading_size=29, body_size=28)

    hist = f.group("native-transcript")
    f.rect(hist, 1000, 490, 500, 74, fill=PALE_GRAY, stroke=MUTED, sw=2, rx=6)
    f.text(hist, 1250, 516, "原生会话历史 Hₜ", size=28, weight="700")
    f.text(hist, 1250, 545, "用户 / assistant / tool", size=28, fill=MUTED)

    offline = f.group("offline-acceptance")
    f.rect(offline, 1190, 690, 365, 105, fill=WHITE, stroke=ORANGE, sw=2.5, rx=6, dash="9 7")
    f.text(offline, 1372, 727, "独立离线验收", size=29, fill=ORANGE, weight="700")
    f.text(offline, 1372, 762, "不进入 tracker / 会话", size=28, fill=MUTED)

    # Minimal flow markers clarify request-local timing.
    f.text(f.layer, 690, 120, "每个用户轮次更新一次；同轮工具调用复用已提交状态", size=28, fill=MUTED)
    f.save(out)


def make_gateway(out: Path):
    f = Figure(
        "native-harness-gateway", 1600, 930,
        "Pi 与 OpenClaw 通过 OpenAI 兼容协议接入，DSH 与 Claude Code 通过 Anthropic 兼容协议接入。网关只在模型请求边界注入临时状态，原生会话和工具循环保留。",
    )
    g = f.group("gateway-connectors")
    # Harnesses to the compatible request protocols and Python gateway.
    f.path(g, "M310 210 L390 210", color=BLUE)
    f.path(g, "M310 330 L390 330", color=BLUE)
    f.path(g, "M640 270 C700 270 700 370 770 370", color=BLUE)
    f.path(g, "M310 590 L390 590", color=TEAL)
    f.path(g, "M310 710 L390 710", color=TEAL)
    f.path(g, "M640 650 C700 650 700 510 770 510", color=TEAL)
    f.path(g, "M1130 440 L1260 440", color=BLUE)
    f.path(g, "M1260 495 L1130 495", color=TEAL)

    # Protocol lanes
    lane = f.group("openai-compatible-lane")
    f.rect(lane, 35, 100, 615, 300, fill=WHITE, stroke=BLUE, sw=2, rx=8)
    f.text(lane, 342, 130, "OpenAI Chat Completions 兼容", size=28, fill=BLUE, weight="700")
    module(f, "pi-native", 65, 160, 245, 100, "Pi",
           ["原生会话 / 工具"], accent=BLUE, tint=PALE_BLUE, heading_size=28, body_size=28)
    module(f, "openclaw-native", 65, 280, 245, 100, "OpenClaw",
           ["原生会话 / 工具"], accent=BLUE, tint=PALE_BLUE, heading_size=28, body_size=28)
    f.rect(lane, 390, 175, 250, 180, fill=PALE_BLUE, stroke=BLUE, sw=2.2, rx=8)
    f.text(lane, 515, 225, "兼容请求", size=29, weight="700")
    f.text(lane, 515, 270, "消息 / 工具", size=28)
    f.text(lane, 515, 310, "协议不重写", size=28, fill=MUTED)

    lane2 = f.group("anthropic-compatible-lane")
    f.rect(lane2, 35, 490, 615, 300, fill=WHITE, stroke=TEAL, sw=2, rx=8)
    f.text(lane2, 342, 520, "Anthropic Messages 兼容", size=28, fill=TEAL, weight="700")
    module(f, "dsh-native", 65, 550, 245, 100, "DSH",
           ["原生会话 / 工具"], accent=TEAL, tint=PALE_TEAL, heading_size=28, body_size=28)
    module(f, "claude-native", 65, 670, 245, 100, "Claude Code",
           ["原生会话 / 工具"], accent=TEAL, tint=PALE_TEAL, heading_size=28, body_size=28)
    f.rect(lane2, 390, 565, 250, 180, fill=PALE_TEAL, stroke=TEAL, sw=2.2, rx=8)
    f.text(lane2, 515, 615, "兼容请求", size=29, weight="700")
    f.text(lane2, 515, 660, "内容块 / 工具", size=28)
    f.text(lane2, 515, 700, "协议不重写", size=28, fill=MUTED)

    gateway = f.group("python-api-gateway")
    f.rect(gateway, 770, 255, 360, 390, fill=PALE_TEAL, stroke=TEAL, sw=3.2, rx=9)
    f.text(gateway, 950, 300, "Python API gateway", size=33, weight="700")
    f.text(gateway, 950, 356, "每轮用户消息更新一次状态", size=28)
    f.text(gateway, 950, 412, "在请求副本加入 state view", size=28)
    f.text(gateway, 950, 468, "不改持久 transcript", size=28)
    f.text(gateway, 950, 524, "保留原生工具与执行器", size=28)
    f.text(gateway, 950, 584, "Agent / tracker 共用模型", size=28, fill=MUTED)
    f.text(f.layer, 1196, 420, "请求", size=28, fill=BLUE, weight="600")
    f.text(f.layer, 1196, 530, "响应", size=28, fill=TEAL, weight="600")

    provider = f.group("model-endpoint")
    f.rect(provider, 1260, 340, 320, 210, fill=PALE_BLUE, stroke=BLUE, sw=2.8, rx=8)
    f.text(provider, 1420, 390, "模型服务 API", size=29, fill=INK, weight="700")
    f.text(provider, 1420, 445, "deepseek-v4.1-flash", size=28, weight="600")
    f.text(provider, 1420, 495, "统一模型标识", size=28, fill=MUTED)

    # Native loop boundary stays with harnesses; there is no common StateForge tool layer.
    note = f.group("native-loop-boundary")
    f.path(note, "M90 838 L1540 838", color=MUTED, sw=2, arrow=False, dash="7 7")
    f.text(note, 815, 805, "工具调用、session 持久化与结果循环仍由各原生 harness 管理", size=28, fill=MUTED, weight="600")
    f.layer.remove(g)
    f.layer.append(g)
    f.path(g, "M770 390 C710 390 700 330 640 330", color=TEAL, sw=3, arrow=True)
    f.path(g, "M770 530 C710 530 700 600 640 600", color=BLUE, sw=3, arrow=True)
    f.text(f.layer, 950, 690, "响应沿原协议交回 harness", size=28, fill=MUTED, weight="600")


    f.save(out)


def make_timeline(out: Path):
    f = Figure(
        "four-turn-order-task", 1600, 980,
        "订单导出任务按四个用户 turn 演进：初始 CSV 与筛选要求，新增两份汇总，第三轮替换折扣来源、排序和格式，第四轮仅中性收尾；第三轮后及最终各有一次独立验收。",
    )
    # Top temporal path
    conn = f.group("turn-connectors")
    centers = [205, 590, 1015, 1400]
    for left, right in zip(centers, centers[1:]):
        f.path(conn, f"M{left + 18} 145 L{right - 18} 145", color=BLUE, sw=3.5)
    card_x = [45, 430, 825, 1250]
    card_w = [320, 320, 375, 305]
    title_y = 235
    body_y = 370
    cards = [
        ("第1轮", ["orders.csv", "只含 paid 订单", "客户折扣率", "created_at 降序"], BLUE, PALE_BLUE),
        ("第2轮", ["新增 customer_totals.json", "新增 status_counts.json", "两份汇总与明细同源"], TEAL, PALE_TEAL),
        ("第3轮", ["改用订单 discount_bps", "包含全部状态", "created_at 升序，稳定并列", "orders.jsonl 替换 CSV", "删除旧 orders.csv", "汇总覆盖全部最终行"], ORANGE, PALE_ORANGE),
        ("第4轮", ["中性收尾", "按原需求完成并验证", "不新增或撤销要求"], BLUE, PALE_GRAY),
    ]
    for idx, (heading, body, accent, tint) in enumerate(cards):
        x, w = card_x[idx], card_w[idx]
        f.circle(conn, centers[idx], 145, 18, fill=WHITE, stroke=accent, sw=3)
        g = f.group(f"turn-{idx + 1}")
        f.rect(g, x, 200, w, 320, fill=tint, stroke=accent, sw=2.5, rx=8)
        f.text(g, x + w / 2, title_y, heading, size=34, weight="700")
        f.lines(g, x + w / 2, body_y, body, size=28,
                gap=42 if idx != 2 else 40)
    # Separate, non-feedback verification lane.
    lane = f.group("offline-evaluations")
    f.rect(lane, 40, 625, 1520, 245, fill=WHITE, stroke=ORANGE, sw=2.5, rx=8, dash="10 8")
    f.text(lane, 90, 663, "独立离线验收｜不回流 tracker｜同一最终需求判据", anchor="start", size=28, fill=ORANGE, weight="700")
    # Dotted associations mark the checkpoints without creating feedback edges.
    f.path(lane, "M1015 520 L1015 710", color=ORANGE, sw=2.5, arrow=True, dash="7 7")
    f.path(lane, "M1400 520 L1400 710", color=ORANGE, sw=2.5, arrow=True, dash="7 7")
    f.rect(lane, 760, 725, 320, 100, fill=PALE_ORANGE, stroke=ORANGE, sw=2, rx=6)
    f.text(lane, 920, 758, "第3轮结束后", size=28, weight="700")
    f.text(lane, 920, 794, "最终需求验收", size=28, fill=MUTED)
    f.rect(lane, 1220, 725, 300, 100, fill=PALE_ORANGE, stroke=ORANGE, sw=2, rx=6)
    f.text(lane, 1370, 758, "最终状态", size=28, weight="700")
    f.text(lane, 1370, 794, "最终需求验收", size=28, fill=MUTED)
    f.save(out)


def rasterize(paths: list[Path], node: str | None, modules: str | None):
    node = node or os.environ.get("BUNDLED_NODE") or shutil.which("node")
    modules = modules or os.environ.get("NODE_PATH")
    if not node or not modules:
        raise RuntimeError("Raster export needs the bundled Node executable and its node_modules path (--node, --node-modules).")
    env = os.environ.copy()
    env["NODE_PATH"] = modules
    script = (
        "const sharp=require('sharp');"
        "const input=process.argv[1], output=process.argv[2];"
        "sharp(input,{density:254}).resize({width:1600}).png().toFile(output)"
        ".then(x=>console.log(JSON.stringify({output,width:x.width,height:x.height})))"
        ".catch(e=>{console.error(e);process.exit(1)});"
    )
    for svg in paths:
        png = svg.with_suffix(".png")
        subprocess.run([node, "-e", script, str(svg), str(png)],
                       check=True, env=env, encoding="utf-8")
        if not png.is_file() or png.stat().st_size < 10_000:
            raise RuntimeError(f"PNG output missing or unexpectedly small: {png}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path,
                        default=Path(__file__).resolve().parents[1] / "figures" / "method")
    parser.add_argument("--node", help="Bundled Node executable")
    parser.add_argument("--node-modules", help="Node module directory containing sharp")
    args = parser.parse_args()
    outdir = args.output_dir
    outputs = [
        outdir / "figure-4-1-stateforge-overview.svg",
        outdir / "figure-4-2-native-harness-gateway.svg",
        outdir / "figure-3-1-four-turn-timeline.svg",
    ]
    make_overview(outputs[0])
    make_gateway(outputs[1])
    make_timeline(outputs[2])
    rasterize(outputs, args.node, args.node_modules)
    for path in outputs:
        print(path)
        print(path.with_suffix(".png"))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"draw_method_figures: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise