"""The figure with its parts to point at: which method changes what you see.

The drawing is the figure itself, as the painter gives it. Each piece in it knows its
part, so a part lights up without anything written over it.
"""

from __future__ import annotations

import colorsys
import hashlib
import html
import inspect
import os
import re
import textwrap
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from pathlib import Path
from typing import Any, Self

import numpy as np

from .._errors import InputError
from ._callouts import with_callouts
from ._layout import Page, Plot, Text, path_of
from ._measure import plain
from ._nouns import COLORS, NOUNS, says_of
from ._paint import as_bytes, part_name
from ._parts import LETTERS, NOT_AROUND, PARTS, Looks

ORDER = (
    "title", "panel_labels", "legend", "x_axis", "y_axis", "x2_axis", "y2_axis",
    "axis_labels", "tick_labels", "axis_lines", "grid", "minor_grid", "borders",
    "stripes", "add_footnote",
)  # fmt: skip
"""Around the data, from the top. The other parts follow in their own order."""
EXAMPLES = {
    "title": '"Your title"', "add_footnote": '"Your note"', "legend": '"top"',
    "x_axis": 'label="Your label"', "y_axis": 'label="Your label"',
    "x2_axis": 'label="Your label"', "y2_axis": 'label="Your label"',
    "stripes": 'color="lavender"', "shading": 'color="lavender"', "bars": 'hatch="//"',
    "censored": 'marker="circle"', "bands": "alpha=0.3",
    "graph_area": "width=6, height=5",
}  # fmt: skip
OF_KIND = {
    "line": "linewidth=3", "point": 'marker="diamond"', "fill": "alpha=0.5",
    "text": "fontsize=10",
}  # fmt: skip
WORDS = {
    "label": "Its text.",
    "color": 'A name such as ``"gray"`` or a code such as ``"#1D4E9E"``.',
    "linewidth": "Width in points.",
    "linestyle": '``"solid"``, ``"dashed"``, ``"dotted"``, ``"dashdot"``, ``(8, 2)``.',
    "marker": 'For example ``"circle"``, ``"square"`` or ``"open circle"``.',
    "markersize": "Size in points.",
    "alpha": "From 0, clear, to 1, full.",
    "hatch": 'A pattern such as ``"//"`` or ``".."``.',
    "edgecolor": 'Color of the outline, for example ``"black"``. ``"none"``: no line.',
    "fontsize": "Size of the letters in points.",
    "bold": "``True`` or ``False``.",
    "italic": "``True`` or ``False``.",
    "underline": "``True`` or ``False``.",
    "visible": "``False`` hides it.",
    "group": "Only for this group.",
    "panel": "Only for this panel.",
    "axis": 'Only for one axis, ``"x"`` or ``"y"``.',
}


@dataclass(frozen=True)
class Item:
    """One name that can be chosen."""

    key: str
    code: str
    """What to write after ``plot``. Empty for an area without a method."""
    words: tuple[tuple[str, str, str], ...]
    """Each word: its name, its value now, and what it takes."""
    says: str
    """What this part is, in one sentence."""
    drawing: str = ""
    """Of a part that is not shown yet: the figure with it."""
    boxes: tuple[tuple[float, float, float, float], ...] = ()
    """Of an area: where it is in the drawing. Left, top, width, height."""

    @property
    def label(self) -> str:
        """As the list shows it: a method, or the noun of an area."""
        return NOUNS[self.key].name if self.boxes else f".{self.key}"


@dataclass(frozen=True)
class Names:
    """A figure whose parts can be pointed at. It shows itself in a notebook."""

    _svg: str
    """The figure alone."""
    _named: str
    """The figure with the names around it."""
    _items: tuple[Item, ...]
    _group: str
    alt: str

    def save(self, path: str | os.PathLike[str]) -> Self:
        """Save it as a web page (``.html``) or as a vector image (``.svg``).

        In the web page the names answer to the mouse. It needs no internet.
        """
        out = Path(path).expanduser()
        if out.suffix.lower() == ".svg":
            out.write_text(_picture(self._named), encoding="utf-8")
            return self
        if out.suffix.lower() != ".html":
            raise InputError(
                f"save(): {out.name!r} must end in .html, a web page whose names "
                "answer to the mouse, or in .svg, a vector image."
            )
        name = html.escape(self.alt)
        out.write_text(
            '<!doctype html>\n<html lang="en">\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width">\n'
            f"<title>{name}</title>\n<style>:root{{color-scheme:light dark}}body{{"
            "margin:2rem auto;max-width:1400px;padding:0 1rem;background:"
            f"light-dark(#fff,#1f1f1f)}}</style>\n{self._repr_html_()}\n</html>\n",
            encoding="utf-8",
        )
        return self

    def __repr__(self) -> str:
        size = max(len(i.label) for i in self._items) + 4
        out = [self.alt]
        for head, hidden in (("In this figure", False), ("Not shown yet", True)):
            some = [i for i in self._items if bool(i.drawing) == hidden]
            out += ["", head] * bool(some)
            for i in some:
                out += textwrap.wrap(
                    i.says.replace("``", ""), 88,
                    initial_indent=f"  {i.label:<{size - 2}}",
                    subsequent_indent=" " * size,
                )  # fmt: skip
        return "\n".join(out)

    def _repr_html_(self) -> str:
        items = self._items
        # The names in the drawing are for the mouse, the first list is for the keys.
        beside = [i for i in items if f'data-key="{i.key}"' in self._named]
        sections = (
            ("In this figure", beside),
            ("Not seen in this figure", [i for i in items if i not in beside]),
        )
        known = hashlib.sha256((self._svg + repr(items)).encode()).hexdigest()[:8]
        seen = [i.key for i in items if not i.drawing]
        first = "legend" if "legend" in seen else seen[0]
        lists = "".join(
            f'<fieldset{" class=ts-parts-keys" * (some is beside)}>'
            f"<legend>{head}</legend>"
            + "".join(self._choice(i, known, first) for i in some) + "</fieldset>"
            for head, some in sections if some
        )  # fmt: skip
        return (
            f'<div class="ts-parts"><style>{_file("parts.css")}{_own_colors()}</style>'
            '<div class="ts-parts-room">'
            f'<figure class="ts-parts-figure">{self._named}</figure>'
            f'<div class="ts-parts-names">{lists}</div>'
            '<div class="ts-parts-about" aria-live="polite">'
            f'{"".join(map(_section, items))}</div>'
            f'<div class="ts-parts-words">{"".join(map(_all_words, items))}</div></div>'
            + "".join(
                f'<template data-key="{i.key}">{i.drawing}</template>'
                for i in items if i.drawing
            )
            + f"<script>{_file('parts.js')}</script></div>"
        )  # fmt: skip

    def _choice(self, item: Item, known: str, first: str) -> str:
        which = {
            **{k: f' data-axis="{k[:-5]}"' for k in ORDER if k.endswith("_axis")},
            "group": f' data-group="{html.escape(self._group)}"',
        }.get(item.key, "")  # fmt: skip
        if item.boxes:
            places = " ".join(",".join(f"{v:.1f}" for v in b) for b in item.boxes)
            which = f' data-boxes="{places}"'
        name = item.label if item.boxes else f"<code>{item.label}</code>"
        return (
            f'<label><input type="radio" name="part-{known}" value="{item.key}" '
            f'data-part="{item.key}"{which}{" checked" * (item.key == first)}>'
            f"{name}</label>"
        )


def with_names(figure: Any) -> Names:
    page, looks = figure._layout_of(), figure._looks()
    svg = _drawing(page, looks, figure.alt)
    parts = [*(k for k in ORDER if k in PARTS or "axis" in k), "group",
             *(k for k in PARTS if k not in ORDER)]  # fmt: skip
    group = next((g for g in figure._spec.groups if f'data-group="{html.escape(g)}"'
                  in svg), "")  # fmt: skip
    items, name = [], figure._spec.name
    for key in parts:
        if key == "x_axis" and figure._spec.round:  # its names have tick_labels()
            continue
        drawing = ""
        if not _drawn(key, svg, group):
            if key not in figure._spec.parts:
                continue
            drawing = _once_shown(figure, key)
            if not drawing:  # it needs something that this figure does not have
                continue
        code = f"{key}({_example(figure, key, group, bool(drawing))})"
        words = _words(figure, key, page, looks)
        items.append(Item(key, code, words, says_of(name, key), drawing))
    for key, boxes in _areas(page).items():
        code = f"layout({EXAMPLES[key]})" if key == "graph_area" else ""
        if boxes:
            items.append(Item(key, code, (), NOUNS[key].says, boxes=tuple(boxes)))
    named = with_callouts(
        svg, page, [(i.key, i.label) for i in items if not i.drawing],
        {i.key: i.boxes for i in items if i.boxes}, group,
    )  # fmt: skip
    return Names(svg, named, tuple(items), group, figure.alt)


def _drawn(key: str, svg: str, group: str) -> bool:
    if key == "group":
        return bool(group)
    mark = f'data-axis="{key[:-5]}"' if key.endswith("_axis") else (
        f'data-part="{key}"')  # fmt: skip
    return mark in svg


def _example(figure: Any, key: str, group: str, hidden: bool) -> str:
    """What a user could write, different from what the figure shows now."""
    spec = figure._spec
    if key == "group":
        return f'"{group}", color="gray"'
    if key == "axis_table" and spec.below and len(spec.below.heads) > 1:
        return ", ".join(f'"{word}"' for word in spec.below.heads)
    if hidden and key not in ("title", "add_footnote"):
        return ""
    if (key == "x_axis" and spec.own_x) or (
        key == "y_axis" and (spec.matrix or "y" in spec.own)
    ):
        return f"{EXAMPLES[key]}, panel={spec.panels[-1].name!r}"
    if key == "y_axis" and spec.round:
        return "limits=(0, 100)"
    return EXAMPLES.get(key) or OF_KIND[PARTS[key].kind]


def _once_shown(figure: Any, key: str) -> str:
    said = {"label": f"Your {'title' if key == 'title' else 'note'}"}
    try:
        new = getattr(figure, key)(**(said if key in ("title", "footnote") else {}))
        page = new._layout_of()
        svg = _drawing(page, new._looks(), new.alt)
    except InputError:
        return ""
    if f'data-part="{key}"' not in svg:
        return ""
    return with_callouts(svg, page, [(key, f".{key}")], {}, "")


# ---- the areas


Rect = tuple[float, float, float, float]


def _areas(page: Page) -> dict[str, list[Rect]]:
    """The places that have a name, though nothing is drawn there."""
    whole = (0.0, 0.0, page.width, page.height)
    out: dict[str, list[Rect]] = {"graph_area": [whole]}
    texts = [(t.part, t.corners) for t in page.texts]
    notes = [c[:, 1].max() for part, c in texts if part == "add_footnote"]
    titles = [c[:, 1].min() for part, c in texts if part == "title"]
    low, high = max(notes, default=0.0), min(titles, default=page.height)
    if notes or titles:
        out["layout_area"] = [(0.0, float(low) + 3, page.width, float(high) - 3)]
    if page.plots:
        plots = [
            (p.left, p.bottom, p.left + p.wide, p.bottom + p.high) for p in page.plots
        ]
        if len(plots) > 1:
            out["cell"] = [_cell(page, page.plots[0].panel.name, plots[0])]
        out["plot_area"] = plots
        out["data_area"] = [box for p in page.plots if (box := _reached(p))]
        out["gutter"] = _between(plots)
    return {
        k: [(a, page.height - d, c - a, d - b) for a, b, c, d in boxes]
        for k, boxes in out.items()
    }


def _cell(page: Page, name: str, plot: Rect) -> Rect:
    """A panel with the texts that belong to it."""
    around = ("panel_labels", "tick_labels", "axis_labels")
    own = [t.corners for t in page.texts if t.panel == name and t.part in around]
    at = np.concatenate([*own, np.array([plot[:2], plot[2:]])])
    (a, b), (c, d) = at.min(axis=0) - 3, at.max(axis=0) + 3
    return float(a), float(b), float(c), float(d)


def _reached(plot: Plot) -> Rect | None:
    """From the lowest to the highest value that is drawn in a plot."""
    ways = [
        path_of(plot, m) for m in plot.marks
        if m.shape != "text" and len(m.x) and PARTS[m.part].kind != "text"
        and m.part not in ("reflines", "shading", "stripes")
    ]  # fmt: skip
    if not ways:
        return None
    at = np.concatenate(ways)
    at = at[np.isfinite(at).all(axis=1)]
    if not len(at):
        return None
    a, b = np.maximum(at.min(axis=0), (plot.left, plot.bottom))
    c, d = np.minimum(at.max(axis=0), (plot.left + plot.wide, plot.bottom + plot.high))
    return float(a), float(b), float(c), float(d)


def _between(plots: list[Rect]) -> list[Rect]:
    """The gaps between neighbors, beside and above each other."""
    out = []
    for a in plots:
        right = [b for b in plots if b[0] >= a[2] and b[1] < a[3] and b[3] > a[1]]
        below = [b for b in plots if b[3] <= a[1] and b[0] < a[2] and b[2] > a[0]]
        if right:
            out.append((a[2], a[1], min(b[0] for b in right), a[3]))
        if below:
            out.append((a[0], max(b[3] for b in below), a[2], a[1]))
    return out


# ---- the drawing


def _drawing(page: Page, looks: Looks, alt: str) -> str:
    """The SVG of the figure. Each piece says its part, and its axis and group."""
    groups = _groups(page)

    def says(thing: Any) -> str:
        about = {
            "part": part_name(thing),
            "axis": getattr(thing, "axis", ""),
            "group": groups.get(id(thing)) or getattr(thing, "group", ""),
        }
        return " ".join(f'data-{k}="{html.escape(v)}"' for k, v in about.items() if v)

    svg = as_bytes(page, looks, "svg", 72, alt, says=says).decode()
    svg = svg[svg.index("<svg") :]
    # It lies in a page of the user: no rule in it may reach further than itself.
    svg = re.sub(r"\s*<metadata>.*?</metadata>|<!--.*?-->", "", svg, flags=re.S)
    svg = re.sub(r"<style type=\"text/css\">.*?</style>", "", svg, flags=re.S)
    svg = re.sub(r"(?<=: )#[0-9a-f]{6}\b", _night, svg)
    return svg.replace("<svg ", f'<svg role="img" aria-label="{html.escape(alt)}" ', 1)


def _groups(page: Page) -> dict[int, str]:
    """The names and numbers that stand in the row of a group."""
    out: dict[int, str] = {}
    for key in page.keys:
        out[id(key)] = key.entry.group
    names = {k.entry.group for k in page.keys} | {
        m.group for p in page.plots for m in p.marks}  # fmt: skip
    for text in page.texts:
        if found := _row_of(text, page, names - {""}):
            out[id(text)] = found
    return out


def _row_of(text: Text, page: Page, names: set[str]) -> str:
    def level(y: float) -> bool:
        return abs(text.y - y) < 0.6 * text.font.size

    if text.part in ("legend", "add_stats"):
        # In a legend of one line, the sample on the left of a name is its own.
        keys = [k for k in page.keys if level(k.y - 0.27 * text.font.size)]
        left = [k for k in keys if k.x < text.x]
        return max(left, key=lambda k: k.x).entry.group if left else ""
    if text.part == "axis_table":
        for other in page.texts:
            if (
                other.part == text.part
                and level(other.y)
                and plain(other.line) in names
            ):
                return plain(other.line)
    return ""


def _night(found: re.Match[str]) -> str:
    """A color with a second one for a dark page: white turns to the ground there."""
    color = found[0]
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    hue, light, much = colorsys.rgb_to_hls(r, g, b)
    dark = colorsys.hls_to_rgb(hue, 0.93 - light * 0.808, much)
    return f"light-dark({color},#{''.join(f'{round(x * 255):02x}' for x in dark)})"


# ---- what stands beside it


def _words(
    figure: Any, key: str, page: Page, looks: Looks
) -> tuple[tuple[str, str, str], ...]:
    method = getattr(type(figure), key)
    known, now = _args(inspect.getdoc(method) or ""), _now(key, looks)
    if key in ("x_axis", "y_axis"):
        known = _args(inspect.getdoc(type(figure).x_axis) or "")
    out = []
    for word, one in inspect.signature(method).parameters.items():
        if word == "self" or (word == "panel" and len(page.plots) < 2):
            continue
        if key == "y_axis" and figure._spec.round and word in NOT_AROUND:
            continue
        name = f"*{word}" if one.kind == one.VAR_POSITIONAL else word
        out.append((name, now.get(word, ""), known.get(name) or WORDS.get(word, "")))
    return tuple(out)


def _now(key: str, looks: Looks) -> dict[str, str]:
    """How the part looks now. What each group has of its own is left out."""
    if key not in PARTS:
        return {}
    if PARTS[key].kind == "text":
        font = looks.font(key)
        look: Mapping[str, Any] = {
            "color": font.color, "fontsize": font.size,
            **{w: getattr(font, w) for w in LETTERS},
        }  # fmt: skip
    else:
        look = looks.look(key)
    return {k: f"{v:g}" if type(v) in (int, float) else str(v) for k, v in look.items()}


@cache
def _args(doc: str) -> dict[str, str]:
    """The first sentence on each argument in a docstring."""
    found = re.findall(r"^    (\*?\w+): (.*(?:\n {8}.*)*)", doc, flags=re.M)
    return {
        name: re.split(r"(?<=\.) (?=[A-Z])", " ".join(text.split()))[0]
        for name, text in found
    }


def _section(item: Item) -> str:
    noun = NOUNS[item.key]
    says = item.says + " Not shown yet: naming it shows it." * bool(item.drawing)
    code = html.escape(f"plot = plot.{item.code}", quote=False)
    method = "" if item.boxes else f"<code>.{item.key}()</code>"
    return (
        f'<section data-key="{item.key}"><h3>{noun.name}{method}</h3>'
        f"<p>{_marked(says)}</p>"
        + (f'<div><pre tabindex="0"><code>{code}</code></pre>'
           '<button type="button">Copy</button></div>' if item.code else "")
        + "</section>"
    )  # fmt: skip


def _all_words(item: Item) -> str:
    """Below the figure, because a long list would fill the window."""
    if not item.words:
        return ""
    rows = "".join(
        f"<dt><code>{word}</code></dt><dd>{_value(now)}{_marked(text)}</dd>"
        for word, now, text in item.words
    )
    return (
        f'<section data-key="{item.key}"><h4>All words of <code>.{item.key}()</code>'
        f"</h4><dl>{rows}</dl></section>"
    )


def _value(now: str) -> str:
    if not now:
        return ""
    sample = f'<i style="background:{html.escape(now)}"></i>' if now[0] == "#" else ""
    return f"<b>{sample}{html.escape(now)}</b>"


def _marked(text: str) -> str:
    return re.sub(r"``(.+?)``", r"<code>\1</code>", html.escape(text, quote=False))


def _own_colors() -> str:
    """Each name in the color of its part. On a dark page the color is lighter."""
    return "".join(
        f'.ts-parts .ts-name[data-key="{key}"]{{--main:light-dark({color},'
        f"color-mix(in srgb,{color} 50%,#fff))}}"
        for key, color in COLORS.items()
    )


def _printed_colors() -> str:
    """The same for a file, in plain rules, which every program for pictures reads."""
    rules = []
    for key, color in COLORS.items():
        name = f'.ts-names [data-key="{key}"]'
        rules.append(f"{name} text, {name} circle {{ fill: {color}; }}")
        rules.append(f"{name} path, {name} rect {{ stroke: {color}; }}")
    return "\n".join(rules)


PRINTED = """
.ts-names text { font: 9px Menlo, Consolas, "Courier New", monospace; fill: #1d4e9e;
  text-anchor: middle; }
.ts-names path, .ts-names rect { fill: none; stroke: #1d4e9e; stroke-width: .8; }
.ts-names .ts-name rect { fill: #fff; }
.ts-names circle { fill: #1d4e9e; }
.ts-names .ts-place text { font: 9.5px Arial, Helvetica, sans-serif; fill: #5b616b; }
.ts-names .ts-place path, .ts-names .ts-place rect { stroke: #5b616b; }
.ts-names .ts-place circle { fill: #5b616b; }
.ts-names .ts-page { stroke: #5b616b; stroke-width: .6; stroke-dasharray: 3 2.5; }
"""


def _picture(svg: str) -> str:
    """The drawing as a file of its own: on white, in the colors of the day."""
    svg = re.sub(r"light-dark\((#\w+),#\w+\)", r"\1", svg)
    found = re.search(r'viewBox="(\S+) (\S+) (\S+) (\S+)"', svg)
    assert found is not None
    x, y, w, h = found.groups()
    ground = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff"/>'
    start = svg.index(">", svg.index("<svg")) + 1
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        f"{svg[:start]}<style>{PRINTED}{_printed_colors()}</style>{ground}{svg[start:]}\n"
    )


@cache
def _file(name: str) -> str:
    return files(__package__).joinpath(name).read_text(encoding="utf-8")
