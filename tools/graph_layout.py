# ruff: noqa: E501, E731, B905
# A drawing: long paths, and names such as X, Y, W and H for places.
"""The page "The layout of a figure": the names of all areas and parts, to point at.

The nouns come from the package (``_nouns.py``), so this page and
``plot.show(names=True)`` always use the same words.
"""

from __future__ import annotations

import html
import json
from collections.abc import Callable
from pathlib import Path

from tabsummary.plot._nouns import COLORS, NOUNS, PURPLE

HERE = Path(__file__).parent
CODE = {
    "title": 'title("Overall survival")',
    "legend": 'legend("top")',
    "panel_labels": "panel_labels(bold=True)",
    "axis_labels": "axis_labels(fontsize=9)",
    "tick_labels": "tick_labels(fontsize=8)",
    "axis_lines": "axis_lines(linewidth=1)",
    "x_axis": 'x_axis(label="Months", ticks="every 6")',
    "y_axis": 'y_axis(label="Survival (%)")',
    "grid": 'grid(color="lightgray")',
    "minor_grid": "minor_grid()",
    "borders": "borders(linewidth=0.6)",
    "add_footnote": 'add_footnote("Hazard ratio: Cox model.")',
    "lines": "lines(linewidth=2)",
    "bands": "bands(alpha=0.3)",
    "fit_lines": "fit_lines(linewidth=2)",
    "points": 'points(marker="circle")',
    "error_bars": "error_bars(linewidth=1)",
    "reflines": 'add_refline(x=12, label="Week 12")',
    "shading": "add_shading(x=(0, 6))",
    "data_labels": "data_labels(fontsize=8)",
    "graph_area": "layout(width=6, height=5)",
    "boxes": "boxes(alpha=0.5)",
    "whiskers": "whiskers(linewidth=1)",
    "medians": "medians(linewidth=2)",
    "means": 'means(marker="diamond")',
    "outliers": 'outliers(marker="open circle")',
    "brackets": 'add_bracket("Placebo", "Drug", text="p = 0.03")',
    "axis_table": 'axis_table("at risk")',
    "add_stats": 'add_stats(loc="lower left")',
    "bars": "bars(alpha=0.8)",
    "cells": "cells(linewidth=2)",
    "colorbar": 'colorbar(label="Mean change", limits=(-20, 20))',
    "areas": 'areas(group="Drug", alpha=0.8)',
    "inner_bars": 'inner_bars(color="navy")',
    "arrows": "arrows(linewidth=1)",
    "marks": 'marks(marker="triangle")',
    "censored": "censored(markersize=8)",
    "text_columns": "text_columns(fontsize=8)",
    "group": 'group("Placebo", color="gray")',
    "stripes": 'stripes(color="lavender")',
}
"""What a reader could write for each part."""
SAYS = {
    "graph_area": "Everything: the whole picture, with its title and notes. Its size is "
    "the size of the file.",
    "add_stats": "The numbers that belong to the figure: median, hazard ratio, p-value.",
}
"""Shorter than in the package, where it is about one figure."""
STEPS = (
    ("Areas", "From the whole picture down to the data"),
    ("Axes", "Lines, ticks and what is written at them"),
    ("Data", "What stands for the values"),
    ("Text", "Words and numbers around the plot"),
)
BAR = (
    "<h2></h2><a></a><p></p>"
    '<div class="line"><pre tabindex="0"></pre><button type="button">Copy</button></div>'
)
"""What the bar above the picture shows of each part. The script fills it."""
AXES = '<path class="axis0" d="M34 14V186H296"/>'


def r(x, y, w, h, rx=6, c="b") -> str:
    return f'<rect class="{c}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/>'


def t(x, y, s, a="middle", rot=0) -> str:
    turn = f' transform="rotate(-90 {x} {y})"' if rot else ""
    return (
        f'<text x="{x}" y="{y}" text-anchor="{a}"{turn} dy=".35em">{html.escape(s)}'
        "</text>"
    )


def ln(d, c="l") -> str:
    return f'<path class="{c}" d="{d}"/>'


def hit(d) -> str:
    """A wide line that nobody sees, so that a thin one is easy to point at."""
    return ln(d, "hit")


def svg(out: list[str], w: int, h: int, label: str) -> str:
    inner = "".join(out)
    out.clear()
    return f'<svg viewBox="0 0 {w} {h}" role="group" aria-label="{label}">{inner}</svg>'


X, Y, W, H = 66, 44, 154, 200
"""The plot in the steps 2 and 3."""
PILL = 236
"""Where the column of names starts."""
DRUG = ((0, 100), (4, 90), (9, 78), (15, 66), (20, 58), (24, 58))
OTHER = ((0, 100), (3, 84), (7, 64), (12, 46), (17, 33), (22, 24), (24, 24))
TIMES = (0, 6, 12, 18, 24)


def drawings() -> tuple[list[str], list[str]]:
    """The four steps, the small plots, and the parts that they show."""
    out: list[str] = []
    used: dict[str, None] = {}

    def g(key, family, body, color="") -> None:
        used[key] = None
        own = f'style="--own:{color or COLORS[key]}"'
        out.append(f'<g class="p {family}" data-k="{key}" {own}>{body}</g>')

    def wash(x, y, w, h) -> str:
        """Light shading that shows how far a part reaches."""
        return r(x, y, w, h, 4, "wash")

    def mx(month) -> float:
        return X + 10 + (W - 20) * month / 24

    def named(key, family, body, y, to, name="") -> None:
        """A part, and its name in the column at the right with a line to it."""
        a, b = to
        name = name or NOUNS[key].name
        g(key, family, body + ln(f"M{PILL} {y}L{a} {b}", "way")
          + f'<circle class="end" cx="{a}" cy="{b}" r="3.5"/>'
          + r(PILL, y - 13, 138, 26) + t(PILL + 69, y, name))  # fmt: skip

    def step(curve, sy, wide=0) -> str:
        """A curve that goes down in steps; ``wide``: the edge of its band."""
        at = [sy(min(100, max(0, v + wide * (m > 0)))) for m, v in curve]
        way = "".join(f"H{mx(m)}V{y}" for (m, _), y in zip(curve[1:], at[1:]))
        return f"M{mx(0)} {at[0]}{way}"

    def band(curve, sy) -> str:
        back = [(mx(0), sy(100))]
        for m, v in curve[1:]:
            back += [(mx(m), back[-1][1]), (mx(m), sy(v - 8))]
        return step(curve, sy, 8) + "".join(f"L{a} {b}" for a, b in back[::-1]) + "Z"

    def ghost(y, h, axes) -> None:
        """What another step explains, in light gray."""
        sy = lambda v: y + 12 + (h - 24) * (100 - v) / 100
        if axes:
            grid = "".join(f"M{X} {sy(v)}H{X + W}" for v in (0, 50, 100))
            text = "".join(t(X - 9, sy(v), str(v), "end") for v in (0, 50, 100))
            text += "".join(t(mx(m), y + h + 15, str(m)) for m in TIMES)
            text += t(X + W / 2, y + h + 35, "Months")
            text += t(14, y + h / 2, "Survival (%)", rot=1)
            frame = ln(f"M{X} {y}V{y + h}H{X + W}", "l")
            out.append(f'<g class="ghost">{ln(grid)}{frame}{text}</g>')
        if y != Y or not axes:
            lines = ln(step(OTHER, sy)) + ln(step(DRUG, sy), "l fat")
            out.append(f'<g class="ghost">{lines}</g>')

    # 1: areas, each with its true edges, and a faint figure in them.
    bar = lambda x, y, w, h=5: r(x, y, w, h, 2.5, "bar")
    g("graph_area", "area", r(1, 1, 374, 338, 8) + t(188, 18, "Graph area"))
    g("layout_area", "area", r(8, 34, 360, 276, 6) + t(188, 52, "Layout area"))
    for x in (16, 204):
        g("cell", "area", r(x, 68, 156, 186, 6) + t(x + 86, 85, "Panel"))
        g("plot_area", "area", r(x + 26, 100, 120, 128, 0)
          + t(x + 86, 115, "Plot area"))  # fmt: skip
        at = [x + 36 + 25 * i for i in range(5)]
        g("data_area", "area", r(x + 36, 130, 100, 88, 0)
          + ln(f"M{x + 36} 131h17v12h20v16h25v14h20v10h18", "l faint")
          + ln(f"M{x + 36} 131h12v28h17v24h20v18h21v16h30", "l faint")
          + t(x + 86, 188, "Data area"))  # fmt: skip
        faint = "".join(bar(v - 6, 236, 12) + bar(v - 6, 285, 12) + bar(v - 6, 296, 12)
                        for v in at)  # fmt: skip
        faint += "".join(bar(x + 9, v, 12) for v in (128, 171, 215))
        out.append(f'<g class="ghost">{faint}{bar(x + 66, 245, 40)}</g>')
    out.append(f'<g class="ghost">{bar(16, 322, 150, 6)}</g>')
    g("gutter", "gap", r(172, 68, 32, 186, 0)
      + ln("M174 268H202M178 264l-4 4l4 4M198 264l4 4l-4 4M172 256V278M204 256V278")
      + t(212, 268, "Gutter", "start"))  # fmt: skip
    steps = [svg(out, 376, 340, "Areas")]

    # 2: axes.
    sy = lambda v: Y + 12 + (H - 24) * (100 - v) / 100
    ghost(Y, H, axes=False)
    right = X + W
    named("minor_grid", "axis", "".join(
        hit(f"M{X} {sy(v)}H{right}") + ln(f"M{X} {sy(v)}H{right}", "l hair")
        for v in (12.5, 37.5, 62.5, 87.5)), sy(37.5), (right - 8, sy(37.5)))  # fmt: skip
    named("grid", "axis", "".join(
        hit(f"M{X} {sy(v)}H{right}") + ln(f"M{X} {sy(v)}H{right}", "l thin")
        for v in (0, 25, 50, 75, 100)), sy(75), (right - 8, sy(75)))  # fmt: skip
    top = f"M{X} {Y}H{right}V{Y + H}"
    named("borders", "axis", hit(top) + ln(top), Y + 4, (right, Y + 4))
    line = f"M{X} {Y}V{Y + H}H{right}"
    ticks = "".join(f"M{mx(m)} {Y + H}v6" for m in TIMES)
    ticks += "".join(f"M{X} {sy(v)}h-6" for v in (0, 25, 50, 75, 100))
    named("axis_lines", "axis", hit(line) + ln(line + ticks, "l mid"),
          Y + H - 14, (right - 3, Y + H))  # fmt: skip
    numbers = "".join(t(X - 10, sy(v), str(v), "end") for v in (0, 25, 50, 75, 100))
    numbers += "".join(t(mx(m), Y + H + 17, str(m)) for m in TIMES)
    shade = wash(X - 38, sy(100) - 11, 30, sy(0) - sy(100) + 22)
    shade += wash(X, Y + H + 8, W + 7, 19)
    named("tick_labels", "axis", shade + numbers, Y + H + 18, (right + 7, Y + H + 17))
    named("axis_labels", "axis", wash(X, Y + H + 30, W + 7, 20)
          + wash(3, sy(100) - 11, 21, sy(0) - sy(100) + 22) + t(X + W / 2, Y + H + 40, "Months")
          + t(14, Y + H / 2, "Survival (%)", rot=1),
          Y + H + 50, (right + 7, Y + H + 40))  # fmt: skip
    g("x_axis", "axis", ln(f"M{X} {Y + H + 54}v6H{right}v-6") + r(X + 42, 311, 70, 26)
      + t(X + W / 2, 324, "X axis"))  # fmt: skip
    g(
        "y_axis",
        "axis",
        ln(f"M6 {Y - 5}v-6H{X}v6") + r(6, 1, 60, 25) + t(36, 13.5, "Y axis"),
    )
    steps.append(svg(out, 376, 340, "Axes"))

    # 3: data.
    ghost(Y, H, axes=True)
    named("shading", "dat", r(mx(0), Y + 1, mx(6) - mx(0), H - 2, 0, "fill"),
          Y + H - 14, (mx(3), sy(8)))  # fmt: skip
    named("bands", "dat", ln(band(DRUG, sy), "fill"), Y + 50, (mx(23), sy(63)))
    named("reflines", "dat", hit(f"M{mx(12)} {Y}V{Y + H}")
          + ln(f"M{mx(12)} {Y}V{Y + H}", "l dash"), Y + 14, (mx(12), Y + 14))  # fmt: skip
    drug, other = step(DRUG, sy), step(OTHER, sy)
    named("lines", "dat", hit(drug) + ln(drug, "l fat") + hit(other)
          + ln(other, "l fat two"), Y + 118, (mx(24), sy(24)))  # fmt: skip
    marks = "".join(f"M{mx(m)} {sy(v) - 7}v14M{mx(m) - 6} {sy(v)}h12"
                    for m, v in ((12.9, 78), (21.6, 58)))  # fmt: skip
    named("censored", "dat", ln(marks, "l mid"), Y + 86, (mx(21.6), sy(58) + 7))
    named("data_labels", "dat", t(mx(20.8), sy(13), "24%"),
          Y + 150, (mx(20.8) + 19, sy(13)))  # fmt: skip
    steps.append(svg(out, 376, 275, "Data").replace("0 0 376", "0 33 376"))

    # 4: text.
    ghost(84, 118, axes=True)
    mid = X + W / 2
    named("title", "text", wash(X, 5, W, 22) + t(mid, 16, "Overall survival"),
          16, (right, 16))  # fmt: skip
    named("legend", "text", wash(X - 28, 33, W + 28, 22)
          + ln(f"M{X - 20} 44h20", "l fat drug") + t(X + 6, 44, "Drug", "start")
          + ln(f"M{X + 56} 44h20", "l fat two") + t(X + 82, 44, "Placebo", "start"),
          46, (right, 44))  # fmt: skip
    named("panel_labels", "text", wash(X, 61, W, 22) + t(mid, 72, "Women"),
          76, (right, 72))  # fmt: skip
    rows = "".join(t(mx(m), y, s) for y, row in (
        (260, (80, 71, 59, 48, 40)), (278, (78, 55, 36, 24, 15)))
        for m, s in zip(TIMES, map(str, row)))  # fmt: skip
    rows += t(5, 260, "Drug", "start") + t(5, 278, "Placebo", "start")
    named("axis_table", "text", wash(0, 248, 224, 42) + rows, 269, (224, 269))
    named("add_stats", "text", wash(0, 295, 224, 21)
          + t(5, 305.5, "Hazard ratio 0.62 (0.45, 0.85)", "start"),
          300, (224, 305))  # fmt: skip
    named("add_footnote", "text", wash(0, 321, 224, 21)
          + t(5, 331.5, "Hazard ratio: Cox model.", "start"),
          331, (224, 331))  # fmt: skip
    steps.append(svg(out, 376, 346, "Text"))

    # Four small plots with parts of their own.
    out.append(AXES)
    for c in (96, 206):
        g(
            "whiskers",
            "dat",
            hit(f"M{c} 52V174")
            + ln(f"M{c} 52V84M{c} 142V166M{c - 12} 52h24M{c - 12} 166h24")
            + (t(c + 18, 58, "Whisker", "start") if c == 96 else ""),
        )
        g(
            "boxes",
            "dat",
            r(c - 34, 84, 68, 58, 2, "fill edge")
            + (t(c, 97, "Box") if c == 96 else ""),
        )
        g(
            "medians",
            "dat",
            ln(f"M{c - 34} 114H{c + 34}", "l fat")
            + (t(c + 40, 114, "Median", "start") if c == 206 else ""),
        )
        g(
            "means",
            "dat",
            f'<path class="dot" d="M{c} 122l6 6l-6 6l-6-6z"/>'
            + (t(c + 40, 131, "Mean", "start") if c == 206 else ""),
        )
    g(
        "outliers",
        "dat",
        '<circle class="ring" cx="206" cy="40" r="4.5"/>'
        + t(217, 40, "Outlier", "start"),
    )
    g(
        "brackets",
        "dat",
        hit("M96 32V24H206V32") + ln("M96 32V24H206V32") + t(151, 13, "Bracket"),
    )
    g("group", "dat", t(96, 209, "Group"))
    g("group", "dat", t(206, 209, "Group"))
    box = svg(out, 310, 240, "Box plot")
    for i in (0, 2):
        g(
            "stripes",
            "gap",
            r(0, 24 + 42 * i, 310, 42, 0)
            + (t(300, 24 + 42 * i + 21, "Stripe", "end") if i == 2 else ""),
        )
    g(
        "text_columns",
        "text",
        r(6, 28, 104, 162)
        + "".join(
            t(58, 48 + 42 * k, one)
            for k, one in enumerate(("Text column", "Women", "Men", "Age 65+"))
        ),
    )
    for i in range(4):
        y = 48 + 42 * i
        e = (178, 200, 164, 186)[i]
        g(
            "error_bars",
            "dat",
            hit(f"M{e - 34} {y}H{e + 34}")
            + ln(f"M{e - 34} {y}H{e + 34}M{e - 34} {y - 5}v10M{e + 34} {y - 5}v10")
            + (t(e, y - 15, "Error bar") if i == 0 else ""),
        )
        g(
            "points",
            "dat",
            f'<rect class="dot" x="{e - 5}" y="{y - 5}" width="10" height="10"/>'
            + (t(e, y - 15, "Marker") if i == 3 else ""),
        )
    g(
        "reflines",
        "dat",
        hit("M244 24V192")
        + ln("M244 24V192", "l dash")
        + t(244, 204, "Reference line"),
    )
    fo = svg(out, 310, 240, "Forest plot")
    out.append(AXES)
    for i, (a, b) in enumerate(((36, 220), (36, 270), (36, 150))):
        y = 38 + 52 * i
        g(
            "bars",
            "dat",
            r(a, y - 13, b - a, 26, 0, "fill edge")
            + (t(50, y, "Bar", "start") if i == 0 else ""),
        )
        if i < 2:
            g(
                "arrows",
                "dat",
                hit(f"M{b} {y}h20")
                + ln(f"M{b} {y}h20M{b + 14} {y - 5}l6 5l-6 5")
                + (t(b + 26, y, "Arrow", "start") if i == 0 else ""),
            )
        if i == 1:
            g("inner_bars", "dat", r(60, y - 8, 120, 16, 0, "fill edge")
              + t(120, y, "Inner bar"))  # fmt: skip
        v = (150, 200, 110)[i]
        g(
            "marks",
            "dat",
            f'<path class="dot" d="M{v} {y - 6}l6 11h-12z"/>'
            + (t(b + 8, y, "Event mark", "start") if i == 2 else ""),
        )
    sw = svg(out, 310, 200, "Patients over time")
    out.append(AXES)
    up = lambda x: 160 - 0.42 * (x - 50)
    band = "M50 134L165 99L280 40V86L165 124L50 186Z"
    g(
        "bands",
        "dat",
        ln(band, "fill") + t(296, 142, "Confidence band", "end"),
    )
    g(
        "fit_lines",
        "dat",
        hit(f"M50 {up(50)}L280 {up(280)}")
        + ln(f"M50 {up(50)}L280 {up(280)}", "l fat")
        + t(196, 74, "Fit line", "end"),
    )
    spots = (
        (58, 172),
        (76, 128),
        (98, 158),
        (120, 108),
        (140, 142),
        (168, 128),
        (186, 88),
        (212, 116),
        (232, 60),
        (258, 88),
        (276, 46),
    )
    g(
        "points",
        "dat",
        "".join(f'<circle class="dot" cx="{a}" cy="{b}" r="4.5"/>' for a, b in spots)
        + t(108, 172, "Marker", "start"),
    )
    g("add_stats", "text", r(40, 18, 96, 26) + t(88, 31, "Statistics"))
    sc = svg(out, 310, 200, "Scatter plot")
    g("tick_labels", "axis", "".join(
        t(98 + 72 * k, 14, one) for k, one in enumerate(("Week 2", "Week 4", "Week 8"))
    ) + "".join(t(54, 40 + 34 * i, one, "end") for i, one in enumerate(("ALT", "AST"))))  # fmt: skip
    shade = lambda x, y, w, h, much: r(
        x, y, w, h, 0, f'fill edge" fill-opacity="{much}'
    )
    much = (0.25, 0.9, 0.5, 0.7, 0.1, 0.35)
    g("cells", "dat", "".join(
        shade(62 + 72 * (i % 3), 24 + 34 * (i // 3), 70, 32, one)
        for i, one in enumerate(much)) + t(97, 40, "Cell"))  # fmt: skip
    g("colorbar", "text", r(92, 104, 160, 58) + t(172, 118, "Color bar")
      + f'<g style="--own:{COLORS["cells"]}">' + "".join(
          shade(102 + 14 * i, 130, 14, 12, (i + 1) / 10) for i in range(10)) + "</g>"
      + t(102, 152, "0") + t(242, 152, "20"))  # fmt: skip
    he = svg(out, 310, 172, "Heat map")
    out.append(AXES)
    g("areas", "dat", ln("M34 14H296V74C210 60 130 50 34 14Z", "fill edge")
      + t(240, 44, "Area"))  # fmt: skip
    g("areas", "dat", ln("M34 14C130 50 210 60 296 74V186H34Z", "fill edge"),
      PURPLE)  # fmt: skip
    g("group", "dat", t(60, 150, "Group", "start"))
    st = svg(out, 310, 200, "States over time")
    return [*steps, box, fo, sw, sc, he, st], [*used]


def graph_layout(link: Callable[[str], str]) -> str:
    """All of it as one piece of HTML. ``link``: the page of a method."""
    drawn, used = drawings()
    steps, small = drawn[: len(STEPS)], drawn[len(STEPS) :]
    info = {}
    for key in used:
        noun = NOUNS[key]
        code = CODE.get(key, "")
        method = code.partition("(")[0]
        info[key] = {
            "name": noun.name,
            "says": SAYS.get(key, noun.says).replace("``", ""),
            "line": f"plot = plot.{code}" if code else "",
            "method": method,
            "link": link(method) if code else "",
        }
    names = ("Box plot", "Forest plot", "Patients over time", "Scatter plot",
             "Heat map", "States over time")  # fmt: skip
    more = "".join(
        f"<figure>{one}<figcaption>{name}</figcaption></figure>"
        for one, name in zip(small, names, strict=True)
    )
    four = "".join(
        f"<section><h3><i>{i}</i>{name}</h3><p>{says}</p>{one}</section>"
        for i, ((name, says), one) in enumerate(zip(STEPS, steps, strict=True), 1)
    )
    css, js = ((HERE / f"graph_layout.{k}").read_text("utf-8") for k in ("css", "js"))
    data = json.dumps(info).replace("<", "\\u003c")
    return (
        f'<div class="graph-layout"><style>{css}</style><div class="room">'
        f'<aside aria-label="The chosen part"><div class="now" aria-live="polite">{BAR}</div></aside>'
        f'<div class="draw"><div class="card">{four}</div></div>'
        f'<div class="more">{more}</div></div>'
        f"<script>(() => {{const INFO={data};{js}}})()</script></div>"
    )


def graph_names(link: Callable[[str], str]) -> str:
    """The same as a table, for a page without the drawing."""
    out = ["| Name | What it is | Method |", "|---|---|---|"]
    for key in NOUNS:
        noun, code = NOUNS[key], CODE.get(key, "")
        name = code.partition("(")[0] or (key if key.endswith("_axis") else "")
        says = SAYS.get(key, noun.says).replace("``", "`").replace("|", "\\|")
        shown = f"[`.{name}()`]({link(name)})" if name else ""
        out.append(f"| {noun.name} | {says} | {shown} |")
    return "\n".join(out)
