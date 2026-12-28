#!/usr/bin/env python3
"""Render docs/bench/chart.svg from the benchmark result files.

Reads every docs/bench/result-*.json written by scripts/benchmark.ps1 and draws
two panels: effective frames per second against the requested rate, and average
CPU (percent of one logical core) with peak working set on top. No third-party
packages are needed.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "docs" / "bench"
OUT = BENCH / "chart.svg"

BG = "#0d1117"
PANEL = "#161b22"
GRID = "#30363d"
TEXT = "#e6edf3"
MUTED = "#8b949e"
BAR = "#e5484d"
BAR2 = "#58a6ff"
TARGET = "#8b949e"


def load():
    runs = []
    for path in sorted(BENCH.glob("result-*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        runs.append(data)
    runs.sort(key=lambda r: (int(r["settings"]["fps"]), r["settings"]["size"]))
    return runs


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def main() -> int:
    runs = load()
    if not runs:
        print("no benchmark results found")
        return 1

    width = 960
    row_h = 58
    top = 92
    panel_h = 190
    height = top + panel_h * 2 + 56 + row_h * len(runs) + 20

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="Segoe UI, Helvetica, Arial, sans-serif">',
        f'<rect width="{width}" height="{height}" fill="{BG}"/>',
        f'<text x="28" y="38" fill="{TEXT}" font-size="20" font-weight="600">BloodCam benchmark</text>',
        f'<text x="28" y="62" fill="{MUTED}" font-size="12">{esc(runs[0]["host"]["cpu"])} · {runs[0]["host"]["cores"]} cores / {runs[0]["host"]["logical"]} threads · {runs[0]["host"]["ram_gb"]} GB RAM · {esc(runs[0]["host"]["os"])}</text>',
        f'<text x="28" y="80" fill="{MUTED}" font-size="12">{esc(runs[0]["tool"]["app"])} · Blood {esc(runs[0]["tool"]["blood"])} · {esc(runs[0]["tool"]["encoder"])} · {esc(runs[0]["tool"]["container"])} · {runs[0]["settings"]["duration_s"]} s captures · scripts/benchmark.ps1</text>',
    ]

    # Panel 1: effective fps vs target fps
    y0 = top
    out.append(f'<rect x="20" y="{y0}" width="{width - 40}" height="{panel_h}" rx="10" fill="{PANEL}" stroke="{GRID}"/>')
    out.append(f'<text x="40" y="{y0 + 26}" fill="{TEXT}" font-size="13" font-weight="600">Captured frames per second (target dashed)</text>')
    chart_x, chart_w = 60, width - 120
    chart_top, chart_bottom = y0 + 46, y0 + panel_h - 26
    max_fps = max(int(r["settings"]["fps"]) for r in runs)
    for t in range(0, max_fps + 1, 10):
        gy = chart_bottom - (chart_bottom - chart_top) * t / max_fps
        out.append(f'<line x1="{chart_x}" y1="{gy:.1f}" x2="{chart_x + chart_w}" y2="{gy:.1f}" stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{chart_x - 8}" y="{gy + 4:.1f}" fill="{MUTED}" font-size="10" text-anchor="end">{t}</text>')
    slot = chart_w / len(runs)
    for i, r in enumerate(runs):
        fps = float(r["results"]["effective_fps"])
        target = float(r["settings"]["fps"])
        cx = chart_x + slot * i + slot / 2
        bw = min(slot * 0.5, 64)
        bh = (chart_bottom - chart_top) * min(fps, max_fps) / max_fps
        out.append(f'<rect x="{cx - bw / 2:.1f}" y="{chart_bottom - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3" fill="{BAR}"/>')
        ty = chart_bottom - (chart_bottom - chart_top) * target / max_fps
        out.append(f'<line x1="{cx - bw / 2 - 6:.1f}" y1="{ty:.1f}" x2="{cx + bw / 2 + 6:.1f}" y2="{ty:.1f}" stroke="{TARGET}" stroke-width="1.5" stroke-dasharray="4 3"/>')
        out.append(f'<text x="{cx:.1f}" y="{chart_bottom - bh - 6:.1f}" fill="{TEXT}" font-size="11" text-anchor="middle">{fps:.0f} fps</text>')
        label = f'{r["settings"]["size"]} @ {int(target)}'
        out.append(f'<text x="{cx:.1f}" y="{chart_bottom + 16}" fill="{MUTED}" font-size="10.5" text-anchor="middle">{esc(label)}</text>')

    # Panel 2: CPU (one core %) and peak RAM
    y0 = top + panel_h + 16
    out.append(f'<rect x="20" y="{y0}" width="{width - 40}" height="{panel_h}" rx="10" fill="{PANEL}" stroke="{GRID}"/>')
    out.append(f'<text x="40" y="{y0 + 26}" fill="{TEXT}" font-size="13" font-weight="600">Average CPU (bar, % of one core) and peak working set (label)</text>')
    chart_top, chart_bottom = y0 + 46, y0 + panel_h - 26
    max_cpu = 100.0
    for t in (0, 25, 50, 75, 100):
        gy = chart_bottom - (chart_bottom - chart_top) * t / max_cpu
        out.append(f'<line x1="{chart_x}" y1="{gy:.1f}" x2="{chart_x + chart_w}" y2="{gy:.1f}" stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{chart_x - 8}" y="{gy + 4:.1f}" fill="{MUTED}" font-size="10" text-anchor="end">{t}%</text>')
    for i, r in enumerate(runs):
        cpu = float(r["results"]["avg_cpu_percent_one_core"])
        ram = float(r["results"]["peak_working_set_mb"])
        cx = chart_x + slot * i + slot / 2
        bw = min(slot * 0.5, 64)
        bh = (chart_bottom - chart_top) * min(cpu, max_cpu) / max_cpu
        out.append(f'<rect x="{cx - bw / 2:.1f}" y="{chart_bottom - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="3" fill="{BAR2}"/>')
        out.append(f'<text x="{cx:.1f}" y="{chart_bottom - bh - 6:.1f}" fill="{TEXT}" font-size="11" text-anchor="middle">{cpu:.0f}% · {ram:.0f} MB</text>')
        label = f'{r["settings"]["size"]} @ {int(r["settings"]["fps"])}'
        out.append(f'<text x="{cx:.1f}" y="{chart_bottom + 16}" fill="{MUTED}" font-size="10.5" text-anchor="middle">{esc(label)}</text>')

    # Table
    y0 = top + panel_h * 2 + 40
    out.append(f'<text x="28" y="{y0}" fill="{TEXT}" font-size="13" font-weight="600">Measured runs</text>')
    headers = ["size", "target", "frames", "effective", "output", "bitrate", "cpu (1 core)", "peak RAM"]
    xs = [40, 170, 260, 350, 460, 610, 740, 880]
    yh = y0 + 26
    for h, x in zip(headers, xs):
        out.append(f'<text x="{x}" y="{yh}" fill="{MUTED}" font-size="11">{esc(h)}</text>')
    for i, r in enumerate(runs):
        ry = yh + 22 + i * row_h
        res = r["results"]
        vals = [
            r["settings"]["size"],
            f'{int(r["settings"]["fps"])} fps',
            f'{res["frames"]}',
            f'{res["effective_fps"]} fps',
            f'{res["output_mb"]} MB',
            f'{res["output_mbps"]} Mbps',
            f'{res["avg_cpu_percent_one_core"]}%',
            f'{res["peak_working_set_mb"]} MB',
        ]
        out.append(f'<line x1="28" y1="{ry - 16}" x2="{width - 28}" y2="{ry - 16}" stroke="{GRID}" stroke-width="1"/>')
        for v, x in zip(vals, xs):
            out.append(f'<text x="{x}" y="{ry}" fill="{TEXT}" font-size="12">{esc(str(v))}</text>')

    out.append("</svg>")
    OUT.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(runs)} runs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
