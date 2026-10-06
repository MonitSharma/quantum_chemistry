#!/usr/bin/env python3
"""Build compact README figures from the canonical N2 geometry records.

This is a plotting/reporting utility only; it does not run chemistry calculations.
"""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "results/project_state/CANONICAL_STATUS.json"
OUT = ROOT / "research/n2/figures"
HARTREE_TO_EV = 27.211386245988

COLORS = {"hci": "#167c80", "hivqe": "#9b6bca", "mps": "#df6a45"}
TEXT = "#243247"
MUTED = "#66758a"
GRID = "#e5eaf0"


def svg_header(title: str, subtitle: str) -> list[str]:
    return [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="600" viewBox="0 0 1000 600">',
        '<rect width="1000" height="600" rx="20" fill="#ffffff"/>',
        f'<text x="72" y="57" font-family="Arial,sans-serif" font-size="27" font-weight="700" fill="{TEXT}">{title}</text>',
        f'<text x="72" y="88" font-family="Arial,sans-serif" font-size="14" fill="{MUTED}">{subtitle}</text>',
    ]


def label(x: float, y: float, value: str, size: int = 13, color: str = TEXT, anchor: str = "middle", weight: str = "400") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-family="Arial,sans-serif" font-size="{size}" font-weight="{weight}" fill="{color}">{value}</text>'


def path(points: list[tuple[float, float]], color: str, width: int = 3, dash: str = "") -> str:
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return "\n".join(
        f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}" stroke-linecap="round"{dash_attr}/>'
        for (x1, y1), (x2, y2) in zip(points, points[1:])
    )


def circle(x: float, y: float, color: str, r: int = 5) -> str:
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}" stroke="#fff" stroke-width="1.5"/>'


def diamond(x: float, y: float, color: str, r: int = 6) -> str:
    return f'<path d="M {x:.1f} {y-r} L {x+r} {y:.1f} L {x:.1f} {y+r} L {x-r} {y:.1f} Z" fill="{color}" stroke="#fff" stroke-width="1.5"/>'


def read_data() -> list[dict]:
    state = json.loads(STATE.read_text())
    geometries = state["systems"]["n2"]["geometries"]
    rows = []
    for record in geometries.values():
        replay = record["our_best_variational"]
        rows.append({
            "r": record["geometry_angstrom"],
            "hci": record["external_hci"]["energy_eh"],
            "hivqe": record["external_hivqe"]["energy_eh"],
            "mps": replay["independent_replay_energy_eh"],
            "label": replay["scientific_label"],
        })
    return sorted(rows, key=lambda row: row["r"])


def curve_svg(rows: list[dict]) -> str:
    width, height = 1000, 600
    left, right, top, bottom = 100, 950, 145, 485
    xmin, xmax = rows[0]["r"], rows[-1]["r"]
    baseline = min(row["hci"] for row in rows)
    ys = [
        (row["hci"] - baseline) * HARTREE_TO_EV for row in rows
    ] + [
        (row["hivqe"] - baseline) * HARTREE_TO_EV for row in rows
    ] + [
        (row["mps"] - baseline) * HARTREE_TO_EV for row in rows
    ]
    ymin, ymax = min(ys) - 0.35, max(ys) + 0.35
    sx = lambda r: left + (r - xmin) / (xmax - xmin) * (right - left)
    sy = lambda e: bottom - (e - ymin) / (ymax - ymin) * (bottom - top)
    out = svg_header("N2 dissociation curve", "CAS(14e,28o) · energies relative to the minimum HCI reference · finite-basis electronic energies")
    for r in (0.8, 1.0, 1.2, 1.5, 2.0, 2.5, 3.0):
        x = sx(r)
        out.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{bottom}" stroke="{GRID}"/>')
        out.append(label(x, bottom + 27, f"{r:.2f}", 12, MUTED))
    step = 2
    y0 = int(ymin / step) * step
    y = y0
    while y <= ymax:
        py = sy(y)
        out.append(f'<line x1="{left}" y1="{py:.1f}" x2="{right}" y2="{py:.1f}" stroke="{GRID}"/>')
        out.append(label(left - 14, py + 4, f"{y:g}", 12, MUTED, "end"))
        y += step
    out.extend([
        f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#738196"/>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="#738196"/>',
        label((left + right) / 2, 548, "N–N bond length R (Å)", 14, TEXT),
        f'<text x="25" y="315" transform="rotate(-90 25 315)" text-anchor="middle" font-family="Arial,sans-serif" font-size="14" fill="{TEXT}">Energy relative to HCI minimum (eV)</text>',
    ])
    series = [("hci", "HCI reference", COLORS["hci"], False), ("hivqe", "HI-VQE reference", COLORS["hivqe"], True), ("mps", "DMRG/MPS retained-checkpoint replay", COLORS["mps"], False)]
    for key, _, color, dashed in series:
        pts = [(sx(row["r"]), sy((row[key] - baseline) * HARTREE_TO_EV)) for row in rows]
        out.append(path(pts, color, 3, "7 6" if dashed else ""))
        for x, y in pts:
            out.append(diamond(x, y, color) if key == "mps" else circle(x, y, color))
    for x, (_, name, color, dashed) in zip((390, 545, 730), series):
        y = 119
        out.append(path([(x, y), (x + 22, y)], color, 3, "7 6" if dashed else ""))
        out.append(label(x + 30, y + 4, name, 11, TEXT, "start"))
    out.append(label(950, 525, "MPS values are exploratory; no point is certified", 11, MUTED, "end"))
    out.append("</svg>")
    return "\n".join(out)


def error_svg(rows: list[dict]) -> str:
    left, right, top, bottom = 100, 950, 145, 485
    xmin, xmax = rows[0]["r"], rows[-1]["r"]
    errors = {key: [(row[key] - row["hci"]) * 1000 for row in rows] for key in ("hivqe", "mps")}
    ymin, ymax = -0.04, max(max(values) for values in errors.values()) + 0.045
    sx = lambda r: left + (r - xmin) / (xmax - xmin) * (right - left)
    sy = lambda e: bottom - (e - ymin) / (ymax - ymin) * (bottom - top)
    out = svg_header("Error along the N2 bond coordinate", "ΔE = method − geometry-matched HCI reference · mHa · positive values are higher in energy")
    for row in rows:
        x = sx(row["r"])
        out.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{bottom}" stroke="{GRID}"/>')
        out.append(label(x, bottom + 27, f"{row['r']:.2f}", 12, MUTED))
    y = 0.0
    while y <= ymax:
        py = sy(y)
        out.append(f'<line x1="{left}" y1="{py:.1f}" x2="{right}" y2="{py:.1f}" stroke="{GRID if y else '#9aa6b5'}" stroke-width="{1.5 if y == 0 else 1}"/>')
        out.append(label(left - 14, py + 4, f"{y:.2f}", 12, MUTED, "end"))
        y += 0.05
    out.extend([
        f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#738196"/>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="#738196"/>',
        label((left + right) / 2, 548, "N–N bond length R (Å)", 14, TEXT),
        f'<text x="25" y="315" transform="rotate(-90 25 315)" text-anchor="middle" font-family="Arial,sans-serif" font-size="14" fill="{TEXT}">Energy difference (mHa)</text>',
    ])
    for key, name, color, shape in [("mps", "DMRG/MPS checkpoint replay (exploratory)", COLORS["mps"], "diamond"), ("hivqe", "HI-VQE reference", COLORS["hivqe"], "circle")]:
        pts = [(sx(row["r"]), sy((row[key] - row["hci"]) * 1000)) for row in rows]
        out.append(path(pts, color, 3, "" if key == "mps" else "7 6"))
        for x, y in pts:
            out.append(diamond(x, y, color) if shape == "diamond" else circle(x, y, color))
    for (name, color, dashed), x in zip([("DMRG/MPS replay", COLORS["mps"], False), ("HI-VQE reference", COLORS["hivqe"], True)], (680, 825)):
        x, y = x, 119
        out.append(path([(x, y), (x + 25, y)], color, 3, "7 6" if dashed else ""))
        out.append(label(x + 34, y + 4, name, 12, TEXT, "start"))
    mps = [v for v in errors["mps"]]
    spread = max(mps) - min(mps)
    out.append(label(950, 525, f"MPS replay error spread (NPE): {spread:.4f} mHa · exploratory only", 11, MUTED, "end"))
    out.append("</svg>")
    return "\n".join(out)


def main() -> None:
    rows = read_data()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "readme_n2_curve.svg").write_text(curve_svg(rows) + "\n", encoding="utf-8")
    (OUT / "readme_n2_errors.svg").write_text(error_svg(rows) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
