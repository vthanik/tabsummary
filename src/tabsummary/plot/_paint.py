"""Draws what the layout has placed. The only file that knows matplotlib.

``pyplot`` is never used, so no window opens and nothing of the user is changed.
"""

from __future__ import annotations

import contextlib
import functools
import io
import re
import warnings
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from html import escape
from typing import Any

import numpy as np

from .._errors import warn
from ._colors import EDGE, INK, SCALE, brightness, hatch_color
from ._layout import Key, Page, Plot, Text, some
from ._measure import RAISED, SCRIPT, families, settings, width
from ._parts import ARROW, DASHES, OUTLINE, PARTS, Looks, is_light, lighter
from ._spec import Mark

STROKES = ("|", "_", "+", "x", ".", ",", "1", "2", "3", "4")
"""Markers without an inside."""


class Painter:
    """``sheet``, ``at``: draw this page on the sheet of another one, at this place."""

    def __init__(
        self, page: Page, looks: Looks, sheet: Painter | None = None,
        at: tuple[float, float] = (0.0, 0.0),
    ) -> None:  # fmt: skip
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
        from matplotlib.transforms import Affine2D

        self.page, self.looks, self.at = page, looks, at
        self.figure: Any
        if sheet:
            self.figure = sheet.figure
        else:
            self.figure = Figure(
                figsize=(page.width / 72, page.height / 72), facecolor="white"
            )
            FigureCanvasAgg(self.figure)
        self.sheet: Page = sheet.sheet if sheet else page
        place = Affine2D().translate(*at).scale(1 / 72)
        self.points = place + self.figure.dpi_scale_trans
        self.pieces: dict[str, tuple[Any, str]] = sheet.pieces if sheet else {}
        """What each drawn thing is, and what the mouse shows at it in a web page."""
        self.axes: list[Any] = []

    def paint(self) -> Any:
        page = self.page
        for box in page.boxes:
            z = 1.0 if box.behind else 3.2
            self._box(box, box.x, box.y, box.w, box.h, box.look, z)
        for s in page.strokes:
            self._line(s, [s.x, s.x2], [s.y, s.y2], s.look, 1.4 if s.behind else 3.0)
        for plot in page.plots:
            self._plot(plot)
        for i, mark in enumerate(page.marks):  # what comes later lies on top
            self._sheet_mark(mark, 2.0 + (i + 1) / (len(page.marks) + 1))
        for key in page.keys:
            self._key(key)
        for text in page.texts:
            self._text(text)
        return self.figure

    # ---- in points of the page

    def _line(
        self, thing: Any, x: Sequence[float], y: Sequence[float],
        look: Mapping[str, Any], z: float, **more: Any,
    ) -> None:  # fmt: skip
        from matplotlib.lines import Line2D

        line = Line2D(
            x, y, transform=self.points, zorder=z, solid_capstyle="butt",
            **{**line_look(look), **more},
        )  # fmt: skip
        self.figure.add_artist(line)
        self._is(line, thing)

    def _box(
        self, thing: Any, x: float, y: float, w: float, h: float,
        look: Mapping[str, Any], z: float,
    ) -> None:  # fmt: skip
        from matplotlib.patches import Rectangle

        box = Rectangle(
            (x, y), w, h, transform=self.points, zorder=z,
            # In the legend, what has an edge in the plot has one too.
            **fill_look(look, isinstance(thing, Key) and "linewidth" in look),
        )  # fmt: skip
        patterned(box, look)
        self.figure.add_artist(box)
        self._is(box, thing)

    def _text(self, text: Text) -> None:
        font, x = text.font, 0.0
        turn = np.radians(text.rotation)
        along, across = (
            np.array([np.cos(turn), np.sin(turn)]),
            np.array([-np.sin(turn), np.cos(turn)]),
        )
        for run in text.line:
            size = font.size * (SCRIPT if run.script else 1.0)
            place = np.array([text.x, text.y]) + along * x
            place = place + across * font.size * RAISED.get(run.script, 0.0)
            letters = self.figure.text(
                *place, run.text, transform=self.points, fontsize=size,
                color=font.color, ha="left", va="baseline", rotation=text.rotation,
                rotation_mode="anchor", parse_math=False, zorder=4.0,
                fontfamily=families(font.names),
                fontweight="bold" if font.bold or run.bold else "normal",
                fontstyle="italic" if font.italic or run.italic else "normal",
            )  # fmt: skip
            self._is(letters, text)
            x += width((run,), font)
        if font.underline and x:  # matplotlib has no underlined letters
            start = np.array([text.x, text.y]) - across * 0.14 * font.size
            xs, ys = np.column_stack([start, start + along * x]).tolist()
            look = {"color": font.color, "linewidth": 0.07 * font.size}
            self._line(text, xs, ys, look, 4.0)

    def _key(self, key: Key) -> None:
        entry = key.entry
        look = self.looks.look(entry.part, entry.group, key=entry.key, own=entry.own)
        kind = PARTS[entry.part].kind
        middle = key.x + key.size / 2
        sign = entry.sign or (entry.part if kind == "point" else "")
        if kind == "line" or entry.sign == entry.part:
            self._line(
                key,
                [key.x, key.x + key.size],
                [key.y, key.y],
                look,
                3.4,
                linestyle=_sample(line_look(look), key.size, bool(sign)),
            )
            if entry.part == "arrows":
                tip = {**look, "marker": ">", "markersize": 5.0}
                self._line(key, [key.x + key.size - 2.5], [key.y], {}, 3.5,
                           **marker_look(tip))  # fmt: skip
        elif kind == "fill":
            high = min(7.0, 1.05 * self.looks.font("legend").size)
            self._box(key, key.x, key.y - high / 2, key.size, high, look, 3.4)
        if sign:
            if entry.sign:
                look = self.looks.look(
                    entry.sign, entry.group, key=entry.sign_key, own=entry.own
                )
            if "arrow" in look.get("marker", ""):
                middle = key.x + 1
            self._line(key, [middle], [key.y], {}, 3.5, **marker_look(look))

    # ---- in the units of the data

    def _plot(self, plot: Plot) -> None:
        from matplotlib.transforms import Bbox, TransformedBbox

        page = self.sheet
        ax = self.figure.add_axes(
            ((self.at[0] + plot.left) / page.width,
             (self.at[1] + plot.bottom) / page.height,
             plot.wide / page.width, plot.high / page.height),
            label=plot.panel.name or "plot", zorder=2.0,
        )  # fmt: skip
        for which, side in (("x", plot.x), ("y", plot.y)):
            # In this order: a new scale would take the limits away.
            if side.scale.log:
                getattr(ax, f"set_{which}scale")("log")
            elif side.scale.steps:
                ways = side.scale.even, side.scale.back
                getattr(ax, f"set_{which}scale")("function", functions=ways)
            ends = side.scale.low, side.scale.high
            getattr(ax, f"set_{which}lim")(
                *(ends[::-1] if side.scale.reverse else ends)
            )
        ax.set_axis_off()
        self.axes.append(ax)

        # A curve at 100% is as thick as everywhere else.
        def room(more: float) -> TransformedBbox:
            size = plot.wide + 2 * more, plot.high + 2 * more
            box = Bbox.from_bounds(plot.left - more, plot.bottom - more, *size)
            return TransformedBbox(box, self.points)

        before = self.figure.dpi_scale_trans
        for z, mark, more in _pieces(plot):
            look = self.looks.look(
                mark.part, mark.group, plot.panel.name, mark.axis, mark.key, mark.own
            )
            if mark.over:
                look["color"] = self._seen(mark, plot.panel.name, look["color"])
            move: Any = ax.transData
            if mark.aside:
                from matplotlib.transforms import ScaledTranslation

                move = move + ScaledTranslation(mark.aside / 72, 0, before)
            for up, one in _to_be_seen(ax, plot, z, mark, look):
                for i, artist in enumerate(self._mark(ax, one, look, move)):
                    artist.set_zorder(LAYER.get(mark.shape, 2.0) + up / 1000)
                    # A bar beyond a limit would show its first two points there.
                    cut = mark.shape == "bars" and _goes_on(plot, one, i)
                    free = mark.shape == "points" and mark.at_bar
                    artist.set_clip_box(room(0.0 if cut else 99.0 if free else more))

    def _seen(self, mark: Mark, panel: str, color: str) -> str:
        """On a dark box the median is white, unless the user chose a color."""
        from matplotlib.colors import to_hex

        assert mark.over is not None
        if any(
            s.part == mark.part and "color" in s.words
            and s.meant(mark.part, mark.group, panel, "", mark.key)
            for s in self.looks.says
        ):  # fmt: skip
            return color
        part, own = mark.over[0], mark.over[1]
        fill = self.looks.look(part, mark.group, panel, own=own)
        light = brightness(to_hex(fill["color"])) > 0.17
        return color if light or fill.get("alpha", 1) < 0.5 else "white"

    def _mark(self, ax: Any, m: Mark, look: Mapping[str, Any], move: Any) -> list[Any]:
        from matplotlib.lines import Line2D
        from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle

        out: list[Any] = []
        if m.shape == "line":
            out = ax.plot(
                m.x, m.y, transform=move, **line_look(look),
                drawstyle="steps-post" if m.steps else "default",
                solid_joinstyle="miter" if m.steps else "round",
                dash_joinstyle="miter" if m.steps else "round",
                solid_capstyle="butt",
            )  # fmt: skip
        elif m.shape == "points":
            sign = marker_look(look)
            sizes = np.ones(len(m.x)) if m.sizes is None else m.sizes
            if len(m.texts) == len(m.x):  # the mouse shows a text at each
                together = [np.array([i]) for i in range(len(m.x))]
            else:
                together = [np.flatnonzero(sizes == s) for s in np.unique(sizes)]
            for i, here in enumerate(together):
                size = sign["markersize"] * float(sizes[here[0]])
                (one,) = ax.plot(m.x[here], m.y[here], ls="none", transform=move,
                                 **{**sign, "markersize": size})  # fmt: skip
                self._is(one, m, i)
                out.append(one)
        elif m.shape == "area":
            out = [
                ax.fill_between(
                    m.x, m.y, m.y2, step="post" if m.steps else None, transform=move,
                    **fill_look(look),
                )
            ]  # fmt: skip
            patterned(out[0], look)
        elif m.shape == "segments":
            assert m.x2 is not None and m.y2 is not None
            level = bool(len(m.x)) and bool(np.all(m.y == m.y2))
            for i, (a, b, c, d) in enumerate(zip(m.x, m.y, m.x2, m.y2, strict=True)):
                more: dict[str, Any] = {}
                if m.caps:
                    more = {
                        "marker": "|" if level else "_",
                        "markersize": m.caps,
                        "markeredgewidth": look.get("linewidth", 1.0),
                        "markevery": [1] if m.caps_at == "end" else None,
                    }
                line = Line2D([a, c], [b, d], transform=move, solid_capstyle="butt",
                              **line_look(look), **more)  # fmt: skip
                ax.add_line(line)
                self._is(line, m, i)
                out.append(line)
        elif m.shape == "arrows":
            assert m.x2 is not None and m.y2 is not None
            for a, b, c, d in zip(m.x, m.y, m.x2, m.y2, strict=True):
                head = FancyArrowPatch(
                    (a, b), (c, d), transform=move, shrinkA=0, shrinkB=0,
                    arrowstyle="-|>,head_length=1,head_width=0.45",
                    mutation_scale=m.caps, **line_look(look),
                )  # fmt: skip
                ax.add_patch(head)
                self._is(head, m)
                out.append(head)
        elif m.shape == "bars":
            assert m.x2 is not None and m.y2 is not None
            shade = self.page.shade if m.values is not None else None
            for i, (a, b, c, d) in enumerate(zip(m.x, m.y, m.x2, m.y2, strict=True)):
                if shade and m.values is not None:
                    look = {**look, "color": shade(float(m.values[i]))}
                bar = Rectangle(
                    (a, b), c - a, d - b, transform=move, **fill_look(look, True)
                )
                patterned(bar, look)
                ax.add_patch(bar)
                self._is(bar, m, i)
                out.append(bar)
        elif m.shape == "polygon":
            shape = Polygon(np.column_stack([m.x, m.y]), closed=True, transform=move,
                            **fill_look(look, True))  # fmt: skip
            patterned(shape, look)
            ax.add_patch(shape)
            out = [shape]
        if m.shape not in ("segments", "arrows", "bars", "points"):
            for one in out:
                self._is(one, m, 0)
        return out

    def _is(self, artist: Any, thing: Any, i: int | None = None) -> None:
        """``i``: which one of a mark. Its text is shown by the mouse in a web page."""
        tip = ""
        if i is not None:
            tip = thing.texts[i] if i < len(thing.texts) else thing.tip or thing.group
        name = f"piece-{len(self.pieces)}"
        artist.set_gid(name)
        self.pieces[name] = thing, tip

    def _sheet_mark(self, m: Mark, z: float) -> None:
        """For figures without axes: everything is in points already."""
        from matplotlib.patches import Polygon

        look = self.looks.look(m.part, m.group, m.panel, key=m.key, own=m.own)
        if m.shape == "line":
            if PARTS[m.part].kind == "fill":  # an outline stays solid
                look |= {"alpha": None, "color": look["edgecolor"]}
            self._line(m, [*m.x], [*m.y], look, z)
            if m.caps:
                self._arrow_head(m, look, z)
        elif m.shape == "points":
            sign = marker_look(look)
            self._line(m, [*m.x], [*m.y], {}, z, linestyle="none", **sign)
        elif m.shape == "polygon":
            if look.get("outlined"):  # by a line of its own, over all areas
                look["linewidth"] = 0.0
            shape = Polygon(np.column_stack([m.x, m.y]), closed=True, zorder=z,
                            transform=self.points, **fill_look(look))  # fmt: skip
            patterned(shape, look)
            self.figure.add_artist(shape)
            self._is(shape, m, 0)

    def _arrow_head(self, m: Mark, look: Mapping[str, Any], z: float) -> None:
        from matplotlib.patches import Polygon

        end, way = (
            np.array([m.x[-1], m.y[-1]]),
            np.array([m.x[-1] - m.x[-2], m.y[-1] - m.y[-2]]),
        )
        way = way / max(float(np.hypot(*way)), 1e-9)
        side = np.array([-way[1], way[0]])
        a, b = end - way * m.caps + side * m.caps * 0.45, end - way * m.caps
        shape = Polygon(
            [end, a, b - side * m.caps * 0.45], closed=True, transform=self.points,
            facecolor=look["color"], edgecolor="none", zorder=z,
        )  # fmt: skip
        self.figure.add_artist(shape)
        self._is(shape, m)


def _pieces(plot: Plot) -> Iterator[tuple[int, Mark, float]]:
    """What is drawn, and how far beyond the plot it can reach, in points.

    A symbol at an edge is drawn whole, also if it stands beside its place there.
    """
    for z, mark in enumerate(plot.marks):
        if mark.shape in ("points", "segments"):
            here = plot.holds(mark.x, mark.y)
            if mark.x2 is not None:
                here = here | plot.holds(mark.x2, mark.y2)
            more = 12.0 if mark.shape == "points" else 2.0 + mark.caps / 2
            yield z, some(mark, here), more + abs(mark.aside)
            if not here.all():
                yield z, some(mark, ~here), 2.0
        elif mark.shape != "text":
            yield z, mark, 2.0


def _goes_on(plot: Plot, m: Mark, i: int) -> bool:
    """Does this bar end beyond the plot?"""
    assert m.x2 is not None and m.y2 is not None
    ends = [plot.x.scale([m.x[i], m.x2[i]]), plot.y.scale([m.y[i], m.y2[i]])]
    return bool(np.min(ends) < -1e-9 or np.max(ends) > 1 + 1e-9)


def _to_be_seen(
    ax: Any, plot: Plot, z: int, m: Mark, look: Mapping[str, Any]
) -> list[tuple[float, Mark]]:
    """Bars too short to be seen are drawn longer, and lie on those beside them."""
    if m.least is None:
        return [(z, m)]
    assert m.x2 is not None
    least = np.where(m.least > 0, m.least + look.get("linewidth", 0.0), 0.0)
    wide = np.abs(plot.x.scale(m.x2) - plot.x.scale(m.x)) * plot.wide
    short = (wide < least) & plot.holds(m.x, m.y) & ~_covered(plot.marks[z + 1 :], m)
    if not short.any():
        return [(z, m)]
    above = max(i for i, o in enumerate(plot.marks) if o.part == m.part)
    return [
        (z, some(m, ~short)),
        (above + 0.5, _longer(ax, some(m, short), least[short])),
    ]


def _covered(later: Sequence[Mark], m: Mark) -> Any:
    """Which of these bars lie behind a later one, from end to end?"""
    assert m.x2 is not None and m.y2 is not None
    out = np.zeros(len(m.x), bool)
    for o in later:
        if o.shape == "bars" and o.x2 is not None and o.y2 is not None:
            for a, b, c, d in zip(o.x, o.y, o.x2, o.y2, strict=True):
                out |= (a <= m.x) & (m.x2 <= c) & (b <= m.y) & (m.y2 <= d)
    return out


def _longer(ax: Any, m: Mark, least: Any) -> Mark:
    """From the same start, or to the left at the end of the plot."""
    size = least * ax.figure.dpi / 72
    start = ax.transData.transform(np.column_stack([m.x, m.y]))[:, 0]
    back = ax.xaxis_inverted()
    start = np.maximum(start - size, ax.bbox.x0) if back else (
        np.minimum(start, ax.bbox.x1 - size))  # fmt: skip
    ends = [
        ax.transData.inverted().transform(np.column_stack([v, np.zeros(len(v))]))[:, 0]
        for v in (start, start + size)
    ]
    return replace(m, x=ends[0], x2=ends[1])


LAYER = {"area": 1.0, "bars": 2.0, "polygon": 2.2, "segments": 2.4, "arrows": 2.4,
         "line": 2.6, "points": 2.8}  # fmt: skip


def line_look(look: Mapping[str, Any]) -> dict[str, Any]:
    """The words of matplotlib for a line."""
    style = look.get("linestyle", "solid")
    out: dict[str, Any] = {}
    if isinstance(style, tuple):
        style = 0, style
    # A dash times a width of 0 is an error in matplotlib.
    style = DASHES.get(style, style) if look.get("linewidth", 1.0) else "-"
    if halo := look.get("halo"):
        from matplotlib.patheffects import withStroke

        wide = look.get("linewidth", 1.0) + 2 * halo
        out["path_effects"] = [withStroke(linewidth=wide, foreground="white")]
    return {
        **out,
        "color": look.get("color", INK), "linewidth": look.get("linewidth", 1.0),
        "linestyle": style,
        "alpha": look.get("alpha"),
    }  # fmt: skip


def _sample(line: Mapping[str, Any], size: float, symbol: bool) -> Any:
    """The dashes of a line in the legend: so short that a gap is seen.

    A symbol in the middle hides a gap there, so dashes need one on each side of it.
    """
    style, wide = line["linestyle"], line["linewidth"]
    if not isinstance(style, tuple):
        return style
    start, dashes = style
    whole = sum(dashes)
    gaps = 2 if symbol and len(dashes) == 2 else 1
    if gaps * whole * wide <= 0.9 * size:
        return style
    shorter = size / (((gaps + 1) * whole - dashes[-1]) * wide)
    return start, tuple(v * shorter for v in dashes)


def marker_look(look: Mapping[str, Any]) -> dict[str, Any]:
    sign, color = look.get("marker", "o"), look.get("color", INK)
    open_ = sign.startswith("open ")
    sign = {"P": "+", "X": "x"}.get(sign, sign) if look.get("thin") else sign
    sign = sign.removeprefix("open ")
    size = look.get("markersize", 4.5) * SCALE.get(sign, 1.0)
    if sign == "arrow":
        sign, size = _arrow(), 2 * ARROW * size  # drawn half as long
    thin = sign in STROKES
    edge = color if open_ or thin else look.get("edge", color)
    wide = 1.0 if thin or open_ else look.get("edgewidth", 0.4)
    if is_light(color) and is_light(edge):  # nobody would see it on white paper
        edge, wide = EDGE, max(wide, OUTLINE)
    return {
        "marker": sign or "None", "markersize": size, "alpha": look.get("alpha"),
        "markeredgecolor": edge, "markeredgewidth": wide,
        "markerfacecolor": "white" if open_ else color,
    }  # fmt: skip


@functools.cache
def _arrow() -> Any:
    """It starts at its point and goes to the right: something still goes on."""
    from matplotlib.path import Path

    half = [(0, 0.05), (0.55, 0.05), (0.55, 0.26), (1, 0)]
    return Path([*half, *((x, -y) for x, y in half[-2::-1]), (0, 0.05)], closed=True)


def fill_look(look: Mapping[str, Any], edged: bool = False) -> dict[str, Any]:
    edge = look.get("edgecolor", INK if edged else "none")
    return {
        "facecolor": look.get("color", "white"), "alpha": look.get("alpha"),
        "edgecolor": edge, "linewidth": look.get("linewidth", 0.0),
        "hatch": look.get("hatch") or None,
    }  # fmt: skip


def patterned(area: Any, look: Mapping[str, Any]) -> None:
    """The lines of a pattern have their own color, not that of the outline."""
    from matplotlib.colors import to_hex, to_rgba

    if not look.get("hatch"):
        return
    alpha = look.get("alpha")
    ground = lighter(look["color"], 1 - (1 if alpha is None else alpha))
    color = hatch_color(to_hex(ground))
    if hasattr(area, "set_hatchcolor"):
        area.set_hatchcolor(color)
    else:  # matplotlib before 3.11 has only this
        area._hatch_color = to_rgba(color, alpha)


# ---- files


@dataclass(frozen=True)
class Placed:
    """A figure on the sheet of a combined one."""

    page: Page
    looks: Looks
    change: Sequence[Callable[..., Any]]
    at: tuple[float, float]


def drawn(
    page: Page, looks: Looks, change: Sequence[Callable[..., Any]] = (),
    placed: Sequence[Placed] = (),
) -> Painter:  # fmt: skip
    """``change``: functions of the user, for what no method of ours can do."""
    sheet = Painter(page, looks)
    every = [(sheet, change)]
    every += [(Painter(p.page, p.looks, sheet, p.at), p.change) for p in placed]
    for painter, functions in every:
        painter.paint()
        for function in functions:
            axes = painter.axes
            function(painter.figure, axes[0] if len(axes) == 1 else axes)
    return sheet


def as_bytes(
    page: Page, looks: Looks, kind: str, dpi: float, about: str,
    change: Sequence[Callable[..., Any]] = (), says: Callable[[Any], str] | None = None,
    placed: Sequence[Placed] = (),
) -> bytes:  # fmt: skip
    """``says``: in an SVG, the attributes of each piece. Then its ground is clear."""
    out = io.BytesIO()
    # Without a date, the same figure always gives the same file.
    known: dict[str, dict[str, Any]] = {
        "svg": {"Date": None}, "pdf": {"CreationDate": None, "Title": about},
    }  # fmt: skip
    when = known.get(kind, {})
    with settings(looks.base().names):
        painter = drawn(page, looks, change, placed)
        extra: dict[str, Any] = {"metadata": when} if when else {}
        if kind == "eps":
            _solid(painter.figure)
        if kind == "tiff":
            extra = {"pil_kwargs": {"compression": "tiff_lzw"}}
        if says:
            extra["transparent"] = True
        with _letters_there():
            painter.figure.savefig(out, format=kind, dpi=dpi, **extra)
    if kind != "svg":
        return out.getvalue()
    text = out.getvalue().decode()

    def named(found: re.Match[str]) -> str:
        thing, tip = painter.pieces[found[1]]
        about = says(thing) if says else f'data-part="{part_name(thing)}"'
        return f"<g {about}>" + (f"<title>{escape(tip)}</title>" if tip else "")

    return re.sub(r'<g id="(piece-\d+)">', named, text).encode()


def as_one_pdf(
    sheets: Sequence[tuple[Page, Looks]], dpi: float, about: str,
    change: Sequence[Callable[..., Any]] = (),
) -> bytes:  # fmt: skip
    """All pictures of a figure, each on a page of its own size."""
    from matplotlib.backends.backend_pdf import PdfPages

    out, known = io.BytesIO(), {"CreationDate": None, "Title": about}
    with (
        settings(sheets[0][1].base().names), _letters_there(),
        PdfPages(out, metadata=known) as pdf,
    ):  # fmt: skip
        for page, looks in sheets:
            pdf.savefig(drawn(page, looks, change).figure, dpi=dpi)
    return out.getvalue()


def _solid(figure: Any) -> None:
    """An EPS file knows no clear colors, so they are mixed with the white paper."""
    from matplotlib.colors import to_rgba_array

    for one in figure.findobj(lambda a: a.get_alpha() is not None):
        share = one.get_alpha()
        one.set_alpha(None)
        for word in ("facecolor", "edgecolor", "color", "markerfacecolor",
                     "markeredgecolor"):  # fmt: skip
            line = hasattr(one, "get_markerfacecolor")
            if not hasattr(one, f"get_{word}") or (word == "color" and not line):
                continue
            color = to_rgba_array(getattr(one, f"get_{word}")())
            seen = color[:, 3] > 0
            color[seen, :3] = 1 - share * (1 - color[seen, :3])
            color[seen, 3] = 1
            if len(color):
                new = color if len(color) > 1 else tuple(color[0])
                getattr(one, f"set_{word}")(new)


@contextlib.contextmanager
def _letters_there() -> Iterator[None]:
    """One warning for all letters that no font of the figure has."""
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        yield
    lost: dict[str, None] = {}
    for one in seen:
        if found := re.match(r"Glyph (\d+) .* missing", str(one.message)):
            lost[chr(int(found[1]))] = None
        else:
            warnings.warn_explicit(one.message, one.category, one.filename, one.lineno)
    if lost:
        warn(
            f"The font has no {', '.join(map(repr, lost))}, so a box stands there. "
            'Write a font of this computer that has them, for example .font("Arial '
            'Unicode MS").',
        )  # fmt: skip


def part_name(thing: Any) -> str:
    """The part that a piece of the page belongs to."""
    return str(thing.part)
