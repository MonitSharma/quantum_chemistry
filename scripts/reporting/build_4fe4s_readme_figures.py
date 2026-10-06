#!/usr/bin/env python3
"""Build the two data-backed SVG figures embedded in the 4Fe–4S README."""

import json
from pathlib import Path
from xml.sax.saxutils import escape


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "4fe4s" / "figures"
PRERUN = ROOT / "research" / "4fe4s" / "prerun" / "results"
QAT_TRIMCI = -327.175


def prerun_rows():
    """Pre-run project points (live QAT FCIDUMP), read from the committed result JSON."""
    rows = []
    bs = PRERUN / "e2_broken_symmetry.json"
    if bs.exists():
        e = json.loads(bs.read_text())["lowest_bs_ms0"]
        rows.append(("Broken-symmetry UHF · 1 det.", 1e3 * (e - QAT_TRIMCI), f"{e:.6f}".replace("-", "−"), "prerun"))
    dm = PRERUN / "e3_dmrg_localized_fiedler.json"
    if dm.exists():
        st = json.loads(dm.read_text())["stages"][-1]
        e = st["energy"]
        rows.append((f"SU(2)-DMRG · M={st['M']} · localized", 1e3 * (e - QAT_TRIMCI), f"{e:.6f}".replace("-", "−"), "prerun"))
    return rows


def text(x, y, value, size=15, fill="#263449", weight="400", anchor="start"):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="Inter,Arial,sans-serif" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}">{escape(str(value))}</text>'
    )


def line(x1, y1, x2, y2, color="#d9e2ec", width=1, dash=None):
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
        f'stroke="{color}" stroke-width="{width}"{dash_attr}/>'
    )


def circle(x, y, radius, color, stroke=None, sw=2):
    edge = stroke or color
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{color}" stroke="{edge}" stroke-width="{sw}"/>'


def diamond(x, y, radius, color, stroke=None):
    edge = stroke or color
    pts = f"{x:.1f},{y-radius:.1f} {x+radius:.1f},{y:.1f} {x:.1f},{y+radius:.1f} {x-radius:.1f},{y:.1f}"
    return f'<polygon points="{pts}" fill="{color}" stroke="{edge}" stroke-width="2"/>'


def svg_start(width, height, title, description):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(description)}</desc>',
        '<rect width="100%" height="100%" rx="22" fill="#ffffff"/>',
    ]


def build_energy_landscape():
    width, height = 1280, 830
    svg = svg_start(
        width,
        height,
        "Reported 4Fe–4S CAS(54e,36o) energy landscape",
        "Project and QAT points are shown separately from finite literature comparisons and extrapolations. Literature calculations have not been verified against the pinned project integrals and state.",
    )
    svg += [
        text(48, 54, "4Fe–4S · reported energy landscape", 27, "#10243e", "700"),
        text(48, 84, "Energy offset from the accepted QAT TrimCI value (−327.175 Eh); lower is further left", 15, "#516174"),
    ]

    plot_left, plot_right = 435, 1110
    plot_top, plot_bottom = 142, 660
    xmin, xmax = -82.0, 280.0
    x_at = lambda val: plot_left + (val - xmin) / (xmax - xmin) * (plot_right - plot_left)

    # Group bands keep tracker/project evidence visually distinct from literature context.
    pre = prerun_rows()
    n_pre = len(pre)
    group_ranges = [(0, 1, "QAT", "#f4f7fb"), (2, 3, "Project", "#eef8f5")]
    if n_pre:
        group_ranges.append((4, 3 + n_pre, "Pre-run", "#e8f1fd"))
    group_ranges += [(4 + n_pre, 7 + n_pre, "Finite literature", "#f7f5ff"), (8 + n_pre, 10 + n_pre, "Extrapolations", "#fff8ed")]
    row_h = (plot_bottom - plot_top) / (11 + n_pre)
    for start, end, label, fill in group_ranges:
        y1 = plot_top + start * row_h - 10
        y2 = plot_top + (end + 1) * row_h - 3
        svg.append(f'<rect x="36" y="{y1:.1f}" width="1198" height="{y2-y1:.1f}" rx="12" fill="{fill}"/>')
        svg.append(text(54, (y1 + y2) / 2 + 5, label.upper(), 11, "#64748b", "700"))

    ticks = [-80, -40, 0, 50, 100, 150, 200, 250]
    for tick in ticks:
        x = x_at(tick)
        svg.append(line(x, plot_top - 8, x, plot_bottom, "#e1e8f0", 1))
        svg.append(text(x, plot_bottom + 28, f"{tick:+g}", 12, "#64748b", anchor="middle"))
    svg.append(line(plot_left, plot_bottom, plot_right, plot_bottom, "#8796a8", 1.5))
    svg.append(line(x_at(0), plot_top - 8, x_at(0), plot_bottom, "#274c77", 2, "5 5"))
    svg.append(text(plot_left, plot_bottom + 54, "Offset from QAT TrimCI reference (mHa)", 13, "#40536a", "600"))
    svg.append(text(plot_right, plot_bottom + 54, "reported energy (Eh)", 12, "#64748b", anchor="end"))

    rows = [
        ("QAT SQD", 262.000, "−326.913", "qat"),
        ("QAT TrimCI · ~6.2×10⁷ det.", 0.000, "−327.175", "qat"),
        ("Project TrimCI · K=10,000", 132.297679, "−327.042702", "project"),
        ("Project EN-PT2 · K=10,000", 102.515011, "−327.072485", "pt2"),
        *pre,
        ("Li–Chan DMRG · D=4,000", -64.6369, "−327.239637", "literature"),
        ("TrimCI+COO · 5.12B · BS1", -67.156, "−327.242156", "literature"),
        ("GPU SU(2)-DMRG · D=12,288", -69.66, "−327.24466", "literature"),
        ("EMO-DMRG · D=20,000 · BS3", -72.036, "−327.247036", "literature"),
        ("TrimCI+COO extrapolation · BS1", -69.1, "−327.2441", "extrap"),
        ("GPU SU(2)-DMRG extrapolations", -72.0, "−327.2471 / −327.2469", "extrap"),
        ("EMO-DMRG extrapolation · BS3", -73.858, "−327.248858", "extrap"),
    ]
    for i, (label, offset, energy, kind) in enumerate(rows):
        y = plot_top + (i + 0.5) * row_h
        color = {"qat": "#3467a5", "project": "#13866d", "prerun": "#1f6fd1", "pt2": "#d9822b", "literature": "#7656a5", "extrap": "#7656a5"}[kind]
        svg.append(text(176, y + 5, label, 13, "#263449", "600" if kind in ("project", "prerun") else "400"))
        x = x_at(offset)
        if kind == "extrap":
            svg.append(diamond(x, y, 7, "#efe7fb", color))
        elif kind == "pt2":
            svg.append(f'<polygon points="{x:.1f},{y-8:.1f} {x+8:.1f},{y+7:.1f} {x-8:.1f},{y+7:.1f}" fill="{color}"/>')
        elif kind == "prerun":
            svg.append(diamond(x, y, 8, color))
        elif kind == "literature":
            svg.append(circle(x, y, 6, color))
        else:
            svg.append(circle(x, y, 7, color))
        svg.append(text(1210, y + 5, energy, 13, color, "700", "end"))

    legend_y = 735
    svg.append(circle(62, legend_y, 6, "#3467a5"))
    svg.append(text(78, legend_y + 5, "finite reported value", 12, "#516174"))
    svg.append(f'<polygon points="290,{legend_y-7} 298,{legend_y+7} 282,{legend_y+7}" fill="#d9822b"/>')
    svg.append(text(308, legend_y + 5, "nonvariational PT2", 12, "#516174"))
    svg.append(diamond(493, legend_y, 7, "#efe7fb", "#7656a5"))
    svg.append(text(510, legend_y + 5, "extrapolated estimate", 12, "#516174"))
    svg.append(text(48, 783, "Project and pre-run points use the live QAT FCIDUMP. Literature points are nominal CAS(54e,36o) context: integrals, orbitals and spin basin not audited.", 12, "#64748b"))
    svg.append('</svg>')
    (OUT / "readme_energy_landscape.svg").write_text("\n".join(svg), encoding="utf-8")


def build_coo_convergence():
    # Supplementary Table S8 of arXiv:2605.22977v1; finite variational BS1 points.
    data = [
        (1.0e6, -327.228131), (2.0e6, -327.230715), (4.0e6, -327.232666),
        (8.0e6, -327.234513), (1.6e7, -327.236084), (3.2e7, -327.237229),
        (6.4e7, -327.238319), (1.0e8, -327.238886), (1.6e8, -327.239507),
        (3.2e8, -327.240207), (6.4e8, -327.240764), (1.28e9, -327.241205),
        (2.56e9, -327.241618), (5.12e9, -327.242156),
    ]
    width, height = 1120, 610
    svg = svg_start(
        width,
        height,
        "TrimCI plus Core-Optimized Orbitals convergence on 4Fe–4S",
        "Fourteen published variational energies for the BS1 basin, plotted against determinant count on a logarithmic axis. The horizontal line is the paper's separate extrapolation, not a variational point.",
    )
    svg += [
        text(48, 50, "TrimCI + Core-Optimized Orbitals · BS1", 25, "#10243e", "700"),
        text(48, 80, "Published finite variational trajectory; logarithmic determinant axis", 14, "#516174"),
    ]
    left, right, top, bottom = 115, 1038, 125, 465
    xlo, xhi = 6, math_log10(5.12e9)
    ylo, yhi = 0, 18
    x_at = lambda n: left + (math_log10(n) - xlo) / (xhi - xlo) * (right - left)
    y_at = lambda gap: bottom - (gap - ylo) / (yhi - ylo) * (bottom - top)

    for tick in range(0, 19, 3):
        y = y_at(tick)
        svg.append(line(left, y, right, y, "#e1e8f0", 1))
        svg.append(text(left - 15, y + 4, f"{tick}", 12, "#64748b", anchor="end"))
    for power in range(6, 10):
        x = x_at(10**power)
        svg.append(line(x, top, x, bottom, "#eef2f6", 1))
        svg.append(text(x, bottom + 27, f"10^{power}", 12, "#64748b", anchor="middle"))
    svg.append(line(left, bottom, right, bottom, "#8796a8", 1.5))
    svg.append(line(left, top, left, bottom, "#8796a8", 1.5))
    svg.append(text(right, top - 13, "Energy above paper extrapolation (mHa)", 12, "#40536a", "600", "end"))
    svg.append(text((left + right) / 2, bottom + 56, "Selected determinants", 13, "#40536a", "600", "middle"))

    extrap = -327.2441
    svg.append(line(left, y_at(0), right, y_at(0), "#d9822b", 2, "7 6"))
    svg.append(text(left + 8, y_at(0) - 11, "paper extrapolation: −327.2441 Eh", 12, "#b76d20", "600"))
    points = []
    for n, energy in data:
        x = x_at(n)
        gap = (energy - extrap) * 1000
        y = y_at(gap)
        points.append((x, y))
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        svg.append(line(x1, y1, x2, y2, "#4b74aa", 2.5))
    for x, y in points:
        svg.append(circle(x, y, 5.5, "#3467a5", "#ffffff", 2))
    svg.append(text(points[0][0] + 9, points[0][1] - 12, "1M · −327.228131", 11, "#3467a5", "600"))
    svg.append(text(points[-1][0] - 8, points[-1][1] - 25, "5.12B · −327.242156", 11, "#3467a5", "600", "end"))
    svg.append(f'<rect x="48" y="535" width="1024" height="42" rx="9" fill="#f4f7fb"/>')
    svg.append(text(65, 561, "The finite series uses COO-optimized orbitals and the paper's BS1 broken-symmetry basin; this is not a project run or an audited match to the pinned FCIDUMP.", 12, "#516174"))
    svg.append('</svg>')
    (OUT / "readme_coo_convergence.svg").write_text("\n".join(svg), encoding="utf-8")


def math_log10(value):
    import math

    return math.log10(value)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    build_energy_landscape()
    build_coo_convergence()


if __name__ == "__main__":
    main()
