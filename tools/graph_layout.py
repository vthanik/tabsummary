# ruff: noqa: E501, E731, N806, B023, B905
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

from tabsummary.plot._nouns import NOUNS

HERE = Path(__file__).parent
CODE = {
    "title": 'title("Overall survival")',
    "legend": 'legend("top")',
    "panel_headings": 'panel_headings(fontweight="bold")',
    "axis_labels": "axis_labels(fontsize=9)",
    "tick_labels": "tick_labels(fontsize=8)",
    "axis_lines": "axis_lines(linewidth=1)",
    "x_axis": 'x_axis(label="Months", ticks="every 6")',
    "y_axis": 'y_axis(label="Survival (%)")',
    "grid": 'grid(color="lightgray")',
    "minor_grid": "minor_grid()",
    "border": "border(linewidth=0.6)",
    "footnote": 'footnote("Hazard ratio: Cox model.")',
    "lines": "lines(linewidth=2)",
    "bands": "bands(alpha=0.3)",
    "fit_lines": "fit_lines(linewidth=2)",
    "points": 'points(marker="circle")',
    "intervals": "intervals(linewidth=1)",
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
    "stats": 'stats(loc="lower left")',
    "bars": "bars(alpha=0.8)",
    "inner_bars": 'inner_bars(color="navy")',
    "arrows": "arrows(linewidth=1)",
    "marks": 'marks(marker="triangle")',
    "censored": 'censored(marker="plus")',
    "text_columns": "text_columns(fontsize=8)",
    "group": 'group("Placebo", color="gray")', "stripes": 'stripes(color="lavender")',
}
"""What a reader could write for each part."""
SAYS = {
    "graph_area": "Everything: the whole picture, with its title and notes. Its size is "
    "the size of the file.",
    "stats": "The numbers that belong to the figure: median, hazard ratio, p-value.",
}
"""Shorter than in the package, where it is about one figure."""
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


def drawings() -> tuple[list[str], list[str]]:
    """The layout and five small plots, and the parts that they show."""
    out: list[str] = []
    used: dict[str, None] = {}

    def g(key, family, body, more="") -> None:
        used[key] = None
        out.append(f'<g class="p {family} {more}" data-k="{key}">{body}</g>')

    def block(key, family, x, y, w, h, name, rot=0) -> None:
        g(key, family, r(x, y, w, h) + t(x + w / 2, y + h / 2, name, rot=rot))

    g("graph_area", "area", r(1, 1, 958, 668, 12) + t(18, 24, "Graph area", "start"))
    block("title", "text", 300, 12, 360, 30, "Title")
    g(
        "layout_area",
        "area",
        r(16, 52, 928, 564, 10) + t(32, 75, "Layout area", "start"),
    )
    block("legend", "text", 300, 62, 360, 28, "Legend")
    g(
        "gutter",
        "gap",
        r(462, 102, 36, 414, 0)
        + t(480, 309, "Gutter", rot=1)
        + ln("M466 480H494M470 476l-4 4l4 4M490 476l4 4l-4 4"),
    )
    for x in (32, 498):
        L = x == 32
        g("cell", "area", r(x, 102, 430, 414, 8) + t(x + 14, 123, "Panel", "start"))
        block("panel_headings", "text", x + 78, 110, 340, 26, "Panel heading")
        if L:
            block("axis_labels", "axis", x + 10, 146, 24, 280, "Axis label", 1)
            block("tick_labels", "axis", x + 38, 146, 24, 280, "Tick labels", 1)
            block("tick_labels", "axis", x + 78, 440, 340, 26, "Tick labels")
            block("axis_labels", "axis", x + 78, 470, 340, 26, "Axis label")
        else:
            block("y_axis", "axis", x + 10, 146, 52, 280, "Y axis", 1)
            block("x_axis", "axis", x + 78, 440, 340, 56, "X axis")
        X, Y, W, H = x + 78, 146, 340, 280
        g(
            "plot_area",
            "area plot",
            r(X, Y, W, H, 0) + (t(X + 10, Y + 15, "Plot area", "start") if L else ""),
        )
        if L:
            g(
                "data_area",
                "area data",
                r(X + 34, Y + 34, W - 68, H - 68, 0)
                + t(X + W / 2, Y + H / 2 + 18, "Data area"),
            )
        tick = [X + 34 + 68 * i for i in range(5)]
        ty = [Y + 34 + 53 * i for i in range(5)]
        if L:
            g(
                "grid",
                "axis",
                "".join(
                    hit(f"M{X} {v}H{X + W}") + ln(f"M{X} {v}H{X + W}", "l thin")
                    for v in ty
                )
                + r(X + W - 104, ty[1] - 10, 70, 20, 4, "lab")
                + t(X + W - 69, ty[1], "Grid lines"),
            )
            g(
                "minor_grid",
                "axis",
                "".join(
                    hit(f"M{X} {v + 26.5}H{X + W}")
                    + ln(f"M{X} {v + 26.5}H{X + W}", "l hair")
                    for v in ty[:4]
                )
                + r(X + W - 140, ty[3] + 16.5, 106, 20, 4, "lab")
                + t(X + W - 87, ty[3] + 26.5, "Minor grid lines"),
            )
        else:
            # plots
            cx = lambda v: tick[0] + 68 * v
            cy = lambda v: ty[0] + 53 * v
            g(
                "shading",
                "dat",
                r(cx(0), Y, 68, H, 0, "fill")
                + t(cx(0.5), Y + H - 34, "Shaded")
                + t(cx(0.5), Y + H - 19, "range"),
            )
            up = [(0, 0.9), (1, 0.55), (2, 0.5), (3, 0.2), (4, 0.15)]
            band = (
                "M"
                + "L".join(f"{cx(a)} {cy(b) - 19}" for a, b in up)
                + "L"
                + "L".join(f"{cx(a)} {cy(b) + 19}" for a, b in up[::-1])
                + "Z"
            )
            g(
                "bands",
                "dat",
                ln(band, "fill") + t(cx(3.2), cy(0.85), "Confidence band"),
                "above",
            )
            g(
                "lines",
                "dat",
                hit("M" + "L".join(f"{cx(a)} {cy(b)}" for a, b in up))
                + ln("M" + "L".join(f"{cx(a)} {cy(b)}" for a, b in up), "l fat")
                + t(cx(1.45), cy(0.12), "Line"),
            )
            lo = [(0, 2.6), (1, 2.2), (2, 2.5), (3, 2.0), (4, 2.15)]
            g(
                "intervals",
                "dat",
                "".join(
                    hit(f"M{cx(a)} {cy(b) - 22}V{cy(b) + 22}")
                    + ln(
                        f"M{cx(a)} {cy(b) - 22}V{cy(b) + 22}M{cx(a) - 5} {cy(b) - 22}h10M{cx(a) - 5} {cy(b) + 22}h10"
                    )
                    for a, b in lo
                )
                + t(cx(3.32), cy(2.72), "Error bar"),
            )
            g(
                "points",
                "dat",
                "".join(
                    f'<circle class="dot" cx="{cx(a)}" cy="{cy(b)}" r="5"/>'
                    for a, b in lo
                )
                + t(cx(1) + 34, cy(2.75), "Marker"),
            )
            g("data_labels", "dat", t(cx(4) + 26, cy(1.5), "Data label", "end"))
            g(
                "reflines",
                "dat",
                hit(f"M{cx(2)} {Y}V{Y + H}")
                + ln(f"M{cx(2)} {Y}V{Y + H}", "l dash")
                + t(cx(2) + 7, Y + H - 14, "Reference line", "start"),
            )
        g(
            "axis_lines",
            "axis",
            hit(f"M{X} {Y}V{Y + H}H{X + W}")
            + ln(
                f"M{X} {Y}V{Y + H}H{X + W}"
                + "".join(f"M{v} {Y + H}v7" for v in tick)
                + "".join(f"M{X} {v}h-7" for v in ty),
                "l mid",
            )
            + (
                r(X + W - 128, Y + H - 27, 122, 20, 4, "lab")
                + t(X + W - 67, Y + H - 17, "Axis line and ticks")
                if L
                else ""
            ),
        )
        if L:
            g(
                "border",
                "axis",
                hit(f"M{X} {Y}H{X + W}V{Y + H}")
                + ln(f"M{X} {Y}H{X + W}V{Y + H}", "l")
                + t(X + W - 10, Y + 15, "Border", "end"),
            )
        if L:
            block("axis_table", "text", X, 530, 340, 30, "Axis table")
        else:
            g(
                "axis_table",
                "text",
                r(X, 530, 340, 30)
                + "".join(
                    t(v, 545, s) for v, s in zip(tick, ("80", "61", "40", "22", "9"))
                ),
            )
    block("stats", "text", 300, 570, 360, 30, "Statistics")
    block("footnote", "text", 16, 628, 928, 30, "Footnote")
    main = svg(out, 960, 670, "Layout of a figure")

    # Five small plots with parts of their own.
    out.append(AXES)
    S = "M34 30H80V56H120V84H178V116H236V140H290"
    g("lines", "dat", hit(S) + ln(S, "l fat") + t(100, 40, "Curve", "start"))
    g(
        "censored",
        "dat",
        "".join(
            ln(f"M{a} {b - 7}v14M{a - 7} {b}h14", "l mid")
            for a, b in ((150, 84), (206, 116), (262, 140))
        )
        + t(300, 96, "Censoring mark", "end")
        + "",
    )
    g(
        "medians",
        "dat",
        hit("M34 100H178V186")
        + ln("M34 100H178V186", "l dash")
        + t(170, 150, "Median", "end"),
    )
    g("axis_table", "text", r(34, 204, 262, 26) + t(165, 217, "Axis table"))
    km = svg(out, 310, 240, "Survival curve")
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
    g(
        "group",
        "text",
        r(54, 196, 84, 26)
        + t(96, 209, "Group")
        + r(164, 196, 84, 26)
        + t(206, 209, "Group"),
    )
    box = svg(out, 310, 240, "Box plot")
    for i in (0, 2):
        g(
            "stripes",
            "gap",
            r(0, 24 + 42 * i, 310, 42, 0)
            + (t(300, 24 + 42 * i + 21, "Stripe", "end") if i == 2 else ""),
        )
    for i in range(4):
        y = 48 + 42 * i
        e = (178, 200, 164, 186)[i]
        g(
            "text_columns",
            "text",
            r(6, y - 13, 104, 26)
            + t(58, y, "Text column" if i == 0 else ("Women", "Men", "Age 65+")[i - 1]),
        )
        g(
            "intervals",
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
    sw = svg(out, 310, 240, "Patients over time")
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
    spots = ((58, 172), (76, 128), (98, 158), (120, 108), (140, 142), (168, 128),
             (186, 88), (212, 116), (232, 60), (258, 88), (276, 46))
    g(
        "points",
        "dat",
        "".join(f'<circle class="dot" cx="{a}" cy="{b}" r="4.5"/>' for a, b in spots)
        + t(108, 172, "Marker", "start"),
    )
    g("stats", "text", r(40, 18, 96, 26) + t(88, 31, "Statistics"))
    sc = svg(out, 310, 240, "Scatter plot")
    return [main, km, box, fo, sw, sc], [*used]


def graph_layout(link: Callable[[str], str]) -> str:
    """All of it as one piece of HTML. ``link``: the page of a method."""
    (main, *small), used = drawings()
    info = {}
    for key in used:
        noun = NOUNS[key]
        tools = [("SAS", noun.sas), ("ggplot2", noun.ggplot2)]
        tools += [("matplotlib", noun.matplotlib)]
        code = CODE.get(key, "")
        info[key] = {
            "name": noun.name,
            "says": SAYS.get(key, noun.says).replace("``", ""),
            "code": code,
            "link": link(code.partition("(")[0]) if code else "",
            "tools": [one for one in tools if one[1]],
        }
    names = ("Survival curve", "Box plot", "Forest plot", "Patients over time",
             "Scatter plot")  # fmt: skip
    more = "".join(
        f"<figure>{one}<figcaption>{name}</figcaption></figure>"
        for one, name in zip(small, names, strict=True)
    )
    css, js = ((HERE / f"graph_layout.{k}").read_text("utf-8") for k in ("css", "js"))
    data = json.dumps(info).replace("<", "\\u003c")
    return (
        f'<div class="graph-layout"><style>{css}</style><div class="room">'
        f'<div class="draw">{main}</div><aside aria-live="polite"></aside>'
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
