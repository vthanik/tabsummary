"""The parts of a figure: how each looks, which figure has which, and what fits.

Everybody reads this table: the methods of a figure, their checks, the layout, the
drawing, the picture of the parts and the pages of the website.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from .._errors import InputError, nearest
from ._colors import INK, SOFT, SYMBOLS
from ._measure import FONTS, Font

LINE = ("color", "linewidth", "linestyle", "alpha")
POINT = ("color", "marker", "markersize", "alpha")
FILL = ("color", "alpha", "hatch", "linewidth")
TEXT = ("color", "fontsize", "fontweight")
WORDS = {"line": LINE, "point": POINT, "fill": FILL, "text": TEXT}


@dataclass(frozen=True)
class Part:
    """One thing that you see in a figure."""

    kind: str
    """``"line"``, ``"point"``, ``"fill"`` or ``"text"``: which words it takes."""
    look: Mapping[str, Any] = field(default_factory=dict)
    around: bool = False
    """Does it stand around the data? A theme can show and hide only those."""
    more: tuple[str, ...] = ()
    """Words beside those of its kind."""


THIN = "#D5D8DC"
PARTS: Mapping[str, Part] = {
    # around the data
    "title": Part("text",
        {"fontsize": 1.15, "fontweight": "bold"}, True),
    "footnote": Part("text",
        {"fontsize": 0.875, "color": INK}, True),
    "legend": Part("text", {}, True),
    "grid": Part("line",
        {"color": "#E3E5E9", "linewidth": 0.6, "linestyle": "solid"}, True),
    "minor_grid": Part("line",
        {"color": "#EEF0F2", "linewidth": 0.5, "linestyle": "solid"}, True),
    "border": Part("line",
        {"color": INK, "linewidth": 0.7, "linestyle": "solid"}, True),
    "axis_lines": Part("line",
        {"color": INK, "linewidth": 0.7, "linestyle": "solid"}, True),
    "axis_labels": Part("text", {}, True),
    "tick_labels": Part("text", {}, True),
    "panel_headings": Part("text",
        {"fontweight": "bold"}, True),
    "stripes": Part("fill",
        {"color": "#F3F4F6"}, True),
    "color_bar": Part("text", {}, True),
    # the data
    "lines": Part("line", {"linewidth": 1.6}),
    "fit_lines": Part("line", {"linewidth": 1.6}),
    "points": Part("point", {"markersize": 4.5}),
    "bars": Part("fill", {"linewidth": 0.6}),
    "inner_bars": Part("fill", {"linewidth": 0.8}),
    "cells": Part("fill", {"linewidth": 1.2}),
    "areas": Part("fill", {"linewidth": 0.5}),
    "bands": Part("fill", {"alpha": 0.16}),
    "boxes": Part("fill",
        {"linewidth": 0.8}),
    "whiskers": Part("line",
        {"color": INK, "linewidth": 0.8, "linestyle": "solid"}),
    "medians": Part("line",
        {"color": INK, "linewidth": 1.6, "linestyle": "solid"}),
    "means": Part("point",
        {"color": INK, "marker": "open D", "markersize": 4.2},
        more=("linewidth", "linestyle")),
    "outliers": Part("point",
        {"marker": "o", "markersize": 3.2}),
    "intervals": Part("line", {"linewidth": 1.1}),
    "censored": Part("point",
        {"marker": "|", "markersize": 6.0}),
    "marks": Part("point", {"markersize": 5.0}),
    "arrows": Part("line", {"color": SOFT, "linewidth": 0.9}),
    "reflines": Part("line",
        {"color": SOFT, "linewidth": 0.8, "linestyle": "dashed"}),
    "shading": Part("fill", {"color": "#E9ECF1"}),
    "brackets": Part("line",
        {"color": INK, "linewidth": 0.7, "linestyle": "solid"}),
    "axis_table": Part("text"),
    "text_columns": Part("text"),
    "data_labels": Part("text", {"fontsize": 0.875}),
    "stats": Part("text"),
}  # fmt: skip

AXES = ("grid", "minor_grid", "border", "axis_lines", "axis_labels", "tick_labels")
ADDED = ("reflines", "shading", "data_labels", "brackets")
"""What ``add_...`` puts in. A figure has it as soon as something was added."""
NOT_AROUND = ("label", "minor_ticks", "scale", "reverse")
"""Words of ``y_axis`` without a meaning if the x axis goes around a center."""

FIGURES: Mapping[str, Mapping[str, bool]] = {
    "survival": {
        "lines": True, "bands": False, "censored": True, "medians": True,
        "intervals": False, "stats": True, "axis_table": True,
        "legend": True, "panel_headings": True, "reflines": True,
    },
    "cumulative_incidence": {
        "lines": True, "bands": False, "censored": False, "intervals": False,
        "stats": True, "axis_table": True, "legend": True, "panel_headings": True,
    },
    "forest": {
        "points": True, "intervals": True, "text_columns": True, "stripes": True,
        "panel_headings": True, "reflines": True,
    },
    "dots": {
        "points": True, "intervals": True, "text_columns": True, "data_labels": False,
        "legend": True, "stripes": True, "reflines": True,
    },
    "volcano": {
        "points": True, "reflines": True, "data_labels": True, "legend": True,
        "panel_headings": True,
    },
    "hazard": {
        "lines": True, "intervals": False, "axis_table": True, "legend": True,
        "panel_headings": True,
    },
    "boxplot": {
        "boxes": True, "whiskers": True, "medians": True, "outliers": True,
        "means": False, "points": False, "axis_table": True, "legend": True,
        "panel_headings": True,
    },
    "means": {
        "lines": True, "points": True, "intervals": True, "axis_table": True,
        "legend": True, "panel_headings": True,
    },
    "concentration": {
        "lines": True, "points": True, "intervals": True, "axis_table": True,
        "legend": True, "panel_headings": True, "reflines": True,
    },
    "hys_law": {
        "points": True, "reflines": True, "data_labels": True, "stats": True,
        "legend": True, "panel_headings": True,
    },
    "lines": {
        "lines": True, "points": True, "means": True, "medians": True,
        "data_labels": True, "axis_table": False, "legend": True,
        "panel_headings": True,
    },
    "spider": {
        "lines": True, "points": True, "marks": True, "reflines": True,
        "data_labels": True, "axis_table": False, "legend": True,
        "panel_headings": True,
    },
    "ecdf": {
        "lines": True, "stats": True, "legend": True, "panel_headings": True,
        "reflines": True,
    },
    "histogram": {
        "bars": True, "lines": True, "legend": True, "panel_headings": True,
    },
    "bars": {
        "bars": True, "data_labels": True, "intervals": False, "axis_table": False,
        "legend": True, "panel_headings": True,
    },
    "butterfly": {
        "bars": True, "data_labels": True, "text_columns": True, "legend": True,
        "panel_headings": True, "stripes": False,
    },
    "profile": {
        "lines": True, "points": True, "bars": True, "arrows": True, "marks": True,
        "shading": True, "data_labels": True, "legend": True, "panel_headings": True,
        "stripes": False,
    },
    "swimmer": {
        "bars": True, "inner_bars": True, "marks": True, "arrows": True,
        "data_labels": True, "text_columns": True, "legend": True,
        "panel_headings": True, "stripes": False,
    },
    "timeline": {
        "bars": True, "marks": True, "arrows": True, "data_labels": True,
        "text_columns": True, "legend": True, "panel_headings": True,
        "stripes": False,
    },
    "states": {
        "areas": True, "axis_table": True, "legend": True, "panel_headings": True,
    },
    "flow": {
        "axes": False, "boxes": True, "arrows": True, "data_labels": True,
        "panel_headings": True, "stripes": True,
    },
    "sankey": {
        "axes": False, "bars": True, "bands": True, "data_labels": True,
        "tick_labels": True, "panel_headings": True, "legend": True,
    },
    "scatter": {
        "points": True, "fit_lines": True, "bands": True, "stats": True,
        "legend": True, "panel_headings": True,
    },
    "bland_altman": {
        "points": True, "lines": True, "bands": True, "reflines": True, "stats": True,
        "legend": True, "panel_headings": True,
    },
    "qq": {
        "points": True, "fit_lines": True, "bands": False, "stats": True,
        "legend": True, "panel_headings": True,
    },
    "dose_response": {
        "lines": True, "points": True, "intervals": True, "fit_lines": True,
        "bands": True, "reflines": True, "stats": True, "axis_table": True,
        "legend": True, "panel_headings": True,
    },
    "roc": {
        "lines": True, "points": True, "reflines": True, "stats": True,
        "legend": True, "panel_headings": True,
    },
    "sunburst": {
        "axes": False, "areas": True, "lines": True, "data_labels": True,
        "panel_headings": True, "legend": True,
    },
    "upset": {
        "axes": False, "bars": True, "points": True, "lines": True, "stripes": True,
        "data_labels": True, "tick_labels": True, "axis_labels": True, "legend": True,
    },
    "venn": {
        "axes": False, "areas": True, "data_labels": True, "tick_labels": True,
        "panel_headings": True,
    },
    "waterfall": {
        "bars": True, "data_labels": False, "marks": True, "reflines": True,
        "legend": True, "panel_headings": True,
    },
    "shift": {
        "points": True, "reflines": True, "shading": True, "stats": True,
        "legend": True, "panel_headings": True,
    },
    "heatmap": {
        "cells": True, "data_labels": True, "color_bar": True, "panel_headings": True,
        "grid": False, "axis_lines": False,
    },
    "missing": {
        "cells": True, "text_columns": True, "axis_table": True, "data_labels": True,
        "legend": True, "grid": False, "axis_lines": False,
    },
    "pairs": {
        "points": True, "bars": True, "stats": True, "legend": True,
    },
    "radar": {
        "lines": True, "points": True, "bands": True, "legend": True,
        "panel_headings": True, "axis_lines": False, "axis_labels": False,
    },
    "figure": {
        "lines": True, "points": True, "bars": True, "bands": True,
        "intervals": True, "axis_table": True, "legend": True,
        "panel_headings": True,
    },
}  # fmt: skip
"""For each figure its parts beside those that all have, and: shown at first?"""


GROUPS: Mapping[str, tuple[str, ...]] = {
    "linewidth": ("lines", "fit_lines", "bars", "inner_bars", "boxes", "areas"),
    "linestyle": ("lines", "fit_lines"),
    "marker": ("points", "outliers", "censored"),
    "markersize": ("points", "outliers", "censored"),
    "hatch": ("bars", "inner_bars", "boxes", "areas"),
}
"""The parts that a word of ``.group()`` changes. Color and alpha change all."""


def parts_of(name: str) -> dict[str, bool]:
    """Every part of a figure, and if it is shown when nothing is said."""
    own = dict(FIGURES[name])
    free = own.pop("axes", True) is False
    around = {"title": True, "footnote": True}
    if not free:
        around |= {k: k not in ("border", "minor_grid") for k in AXES}
    return {**around, **own}


# ---- what the user can write

DASHES: Mapping[str, Any] = {
    "solid": "-", "dashed": (0, (5, 1.6)), "dotted": (0, (1.3, 1.3)),
    "dashdot": (0, (6, 1.5, 1.2, 1.5)),
}  # fmt: skip
SIGNS = {"-": "solid", "--": "dashed", ":": "dotted", "-.": "dashdot"}
MARKERS = {**SYMBOLS, "none": ""}
ARROW = 2.4
"""So much longer than wide is the marker ``"arrow"``, which starts at its point."""
HATCHES = "/\\|-+xoO.*"
WEIGHTS = ("normal", "bold")
FOREIGN = {
    "lw": "linewidth", "width": "linewidth", "ls": "linestyle", "dash": "linestyle",
    "linetype": "linestyle", "c": "color", "colour": "color", "fill": "color",
    "col": "color", "facecolor": "color", "size": "fontsize", "ms": "markersize",
    "symbol": "marker", "shape": "marker", "weight": "fontweight", "bold": "fontweight",
    "thickness": "linewidth", "opacity": "alpha",
    "angle": "rotation",
    "position": "loc", "pos": "loc", "location": "loc", "columns": "ncols",
    "ncol": "ncols", "min": "limits", "max": "limits", "lim": "limits",
    "range": "limits", "show": "visible", "text": "label", "name": "label",
    "frameon": "border", "frame": "border", "box": "border",
    "log": "scale", "step": "ticks", "breaks": "ticks", "vjust": "y", "hjust": "x",
}  # fmt: skip


ONE_FONT = 'All texts of a figure have one font. Write .font("Arial").'
SLANTED = 'Write the text as tabreport.markdown("*P. falciparum*").'
SAYS = {
    ("group()", "label"): 'Another name: .texts({"Old name": "New name"}).',
    ("group()", "name"): 'Another name: .texts({"Old name": "New name"}).',
    ("group()", "order"): "The order is that of levels=, where the figure is made.",
    ("boxes()", "width"): "The boxes share the room that there is. linewidth= is the "
                          "width of their lines.",
    ("bars()", "width"): "The bars share the room that there is. linewidth= is the "
                         "width of their lines.",
    ("intervals()", "capsize"): "The ends of the intervals have one fixed width.",
    ("whiskers()", "capsize"): "The ends of the whiskers have one fixed width.",
    ("data_labels()", "rotation"): "The numbers turn by themselves if they have no "
                                   "room.",
}  # fmt: skip
"""By method and word of another tool: what to do instead."""


def not_known(where: str, word: str, known: Sequence[str]) -> InputError:
    """An error that names our word for theirs."""
    if says := SAYS.get((where, word)):
        return InputError(f"{where}: {word}= is not known. {says}")
    if "fontsize" in known and word in ("family", "fontfamily", "fontname", "font"):
        return InputError(f"{where}: {word}= is not known. {ONE_FONT}")
    if "fontsize" in known and word in ("fontstyle", "italic", "style"):
        return InputError(f"{where}: {word}= is not known. {SLANTED}")
    if "marker" in known and word in ("fillstyle", "fill", "filled"):
        return InputError(
            f'{where}: {word}= is not known. Write marker="open circle" for a symbol '
            "that is not filled."
        )
    if word == "transparency" and "alpha" in known:
        return InputError(
            f"{where}: transparency= is not known. Write alpha=, which is the other "
            "way round: 1 is full and 0 is clear. A transparency of 0.7 is alpha=0.3."
        )
    if word.endswith("attrs"):
        some = [w for w in known if w in {w for words in WORDS.values() for w in words}]
        return InputError(
            f"{where}: {word}= is not known. Write its words one by one: "
            f"{', '.join(f'{w}=' for w in some)}."
        )
    ours = FOREIGN.get(word)
    if word == "pattern":
        ours = "linestyle" if "linestyle" in known else "hatch"
    if word in ("size", "s") and "markersize" in known:
        ours = "markersize"
    if ours in known:
        return InputError(f"{where}: {word}= is not known. Write {ours}=.")
    return InputError(
        f"{where}: {word}= is not known. {nearest(word, known, 'Words are')}"
    )


def checked(where: str, word: str, value: Any) -> Any:
    """One word that says how a part looks."""
    number = isinstance(value, int | float) and not isinstance(value, bool)
    if word == "color":
        from matplotlib.colors import is_color_like

        if not isinstance(value, str) or not is_color_like(value):
            if isinstance(value, str) and is_color_like(f"#{value[2:]}"):
                if value[:2].upper() in ("CX", "0X"):
                    raise InputError(
                        f"{where}: {value!r} is not a color here. Write '#{value[2:]}'."
                    )
            raise InputError(
                f"{where}: {value!r} is not a color. Write a name such as 'orange' or "
                "a code such as '#c8553d'."
            )
    elif word in ("linewidth", "markersize", "fontsize"):
        if not number or not 0 < value <= 100:
            raise InputError(
                f"{where}: {word}= is a number of points above 0, not {value!r}."
            )
    elif word == "alpha":
        if not number or not 0 <= value <= 1:
            raise InputError(
                f"{where}: alpha= is a number from 0 (clear) to 1 (full), not "
                f"{value!r}."
            )
    elif word == "linestyle":
        value = SIGNS.get(value, value) if isinstance(value, str) else value
        if not isinstance(value, str) or value not in DASHES:
            raise InputError(
                f"{where}: {value!r} is not a line style. "
                + nearest(value, DASHES, "Line styles are")
            )
    elif word == "marker":
        from matplotlib.lines import Line2D

        signs = {m for m in Line2D.markers if isinstance(m, str) and m.strip(" ")}
        if isinstance(value, str) and value in MARKERS:
            value = MARKERS[value]
        elif isinstance(value, str) and value.removeprefix("open ") in MARKERS:
            value = "open " + MARKERS[value.removeprefix("open ")]
        elif not isinstance(value, str) or value not in signs - {"None", "none"}:
            raise InputError(
                f"{where}: {value!r} is not a marker. "
                + (
                    "Did you mean 'down'?"
                    if "down" in str(value).lower()
                    else nearest(
                        value, [m for m in MARKERS if m != "none"], "Markers are"
                    )
                )
            )
    elif word == "hatch":
        if not isinstance(value, str) or value.strip(HATCHES):
            raise InputError(
                f"{where}: hatch= is a pattern such as '//' or '..', not {value!r}."
            )
    elif word == "fontweight" and value not in WEIGHTS:
        raise InputError(f"{where}: fontweight= is 'normal' or 'bold', not {value!r}.")
    elif word in ("visible", "border") and not isinstance(value, bool):
        raise InputError(f"{where}: {word}= is True or False, not {value!r}.")
    return value


def lighter(color: str, share: float) -> str:
    """So much of the way to white."""
    from matplotlib.colors import to_hex, to_rgb

    r, g, b = (v + (1 - v) * share for v in to_rgb(color))
    return to_hex((r, g, b))


# ---- what was said


@dataclass(frozen=True)
class Say:
    """One call of a method."""

    part: str
    words: Mapping[str, Any] = field(default_factory=dict)
    group: str | None = None
    panel: str | None = None
    axis: str | None = None
    key: str | None = None
    """Only for the one thing that an ``add_...`` put in."""

    def meant(self, part: str, group: str, panel: str, axis: str, key: str) -> bool:
        if self.part == "group":
            return self.group == group
        return self.part == part and all(
            said is None or said == here
            for said, here in (
                (self.group, group), (self.panel, panel), (self.axis, axis),
                (self.key, key),
            )
        )  # fmt: skip


@dataclass(frozen=True)
class Looks:
    """All that was said, asked for one part at a time. What is said later wins."""

    says: tuple[Say, ...]
    shown: Mapping[str, bool]
    """The parts of the figure, and if each is shown when nothing is said."""

    def base(self) -> Font:
        out = Font()
        for say in self.says:
            if say.part == "font":
                if names := say.words.get("names"):
                    out = replace(out, names=(*names, *FONTS))
                out = replace(out, size=say.words.get("fontsize", out.size))
                out = replace(out, color=say.words.get("color", out.color))
        return out

    def words(
        self, part: str, group: str = "", panel: str = "", axis: str = "",
        key: str = "",
    ) -> dict[str, Any]:  # fmt: skip
        """Only what the user said, the last of each word."""
        out: dict[str, Any] = {}
        for say in self.says:
            if say.meant(part, group, panel, axis, key):
                out |= say.words
        return out

    def visible(
        self, part: str, group: str = "", panel: str = "", axis: str = "",
        key: str = "",
    ) -> bool:  # fmt: skip
        """Naming a part shows it. ``visible=False`` hides it, or a whole group."""
        if part not in self.shown and part not in ADDED:
            return False
        out = bool(key) or self.shown.get(part, True)  # what was put in is seen
        hidden = False
        for say in self.says:
            if not say.meant(part, group, panel, axis, key):
                continue
            if say.part == "group":
                hidden = not say.words.get("visible", not hidden)
            else:
                out = say.words.get("visible", True)
        return out and not hidden

    def look(
        self, part: str, group: str = "", panel: str = "", axis: str = "",
        key: str = "", own: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:  # fmt: skip
        """``own``: the words that come from its group or its meaning.

        ``.group("Placebo", linewidth=2)`` changes those and the parts in ``GROUPS``:
        a wider curve, and not wider whiskers or lines to the median.
        """
        own = own or {}
        thin = part == "medians" and "halo" not in own
        of_group = {"color"} & own.keys() if thin else own.keys()
        of_group |= {w for w, parts in GROUPS.items() if part in parts}
        if "color" in of_group:
            of_group |= {"alpha"}
        words = WORDS[PARTS[part].kind] + PARTS[part].more
        out = {**PARTS[part].look, **own}
        for say in self.says:
            if say.meant(part, group, panel, axis, key):
                takes = of_group if say.part == "group" else words
                if say.part == "group" and part == "intervals" and own.get(
                    "color") == INK:  # fmt: skip
                    takes = {*takes} - {"color"}  # black on a bar of any color
                new = {k: v for k, v in say.words.items() if k in takes}
                if say.part == "group" and "alpha" in new and "alpha" not in own:
                    # A band is light already, and stays lighter than its line.
                    new["alpha"] *= PARTS[part].look.get("alpha", 1)
                out |= new
        if light := out.pop("tint", 0):  # a part of a bar, lighter than its group
            out["color"] = lighter(out["color"], light)
        if out.pop("open", False):  # what it means stays with another symbol
            out["marker"] = f"open {out['marker'].removeprefix('open ')}"
        return out

    def font(
        self, part: str, group: str = "", panel: str = "", axis: str = "",
        key: str = "", own: Mapping[str, Any] | None = None,
    ) -> Font:  # fmt: skip
        """The letters of a part. Its own size is a share of the base size."""
        base, own = self.base(), {**PARTS[part].look, **(own or {})}
        # The color of a group is that of its bars. A number on them stays readable.
        texts = [s for s in self.says if s.part != "group"]
        said = replace(self, says=tuple(texts)).words(part, group, panel, axis, key)
        size = said.get("fontsize", round(own.get("fontsize", 1.0) * base.size, 2))
        color = said.get("color", base.color)
        bold = said.get("fontweight", own.get("fontweight", "normal")) == "bold"
        return replace(base, size=float(size), bold=bold, color=color)
