"""Two or three levels of categories as rings, for example body system and term."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Data, Mask
from .._errors import InputError
from .._groups import many, unnamed
from .._names import in_text
from . import _levels, _read
from ._base import SIZE, SMALL, Draft, Entry, Figure, bar_look, figure, wide
from ._canvas import fit_height, ink_on, room, sheet, shorter, write
from ._colors import EDGE, SOFT, Style, check_colors
from ._sets import groups_of

OTHER, UNKNOWN = "Other", "Not recorded"
MOST = 8
"""So many categories in the first ring can be told apart."""
RINGS = {2: (32.0, 62.0, 90.0), 3: (30.0, 58.0, 128.0, 152.0)}
"""The radius of the middle, and where each ring ends. In points."""
LINE = 1.3 * SIZE
AWAY = 17.0
"""From the outer ring to the names beside it."""
FAR = 42.0
"""The same if many names crowd at one side. Their lines are then easier to follow."""
TURNS = 24
"""So many places where the first piece can begin."""


@figure(
    "x_axis", "y_axis", "x_lines", "y_lines", "panels", "marks", "numbers_below",
    "per_page",
)  # fmt: skip
def sunburst(
    data: IntoDataFrame | None = None,
    rings: Sequence[str] | None = None,
    *,
    smallest: float | None = None,
    unit: str | None = None,
    **words: Any,
) -> Figure:
    """Draw a sunburst chart: nested categories as rings.

    Each row of the data counts once, so the segments add up to the whole. For adverse
    events, these are events, not subjects. With ``by``, each group has its own page.

    Args:
        data: Data frame to divide. **Every row counts once**, so a subject with several
            rows counts several times. Select rows with ``where``.
        rings: Two or three columns, from the innermost to the outermost ring, for
            example ``rings=["AEBODSYS", "AEDECOD"]``. The first is the broadest
            category. The inner ring shows up to 8 categories; the others are combined
            into "Other". Empty cells are shown as "Not recorded".
        smallest: Share of the whole below which segments are combined into "Other",
            from 0 to 0.5. For example, ``smallest=0.02`` is 2%. Default: 1% for two
            rings, 2% for three. ``0`` combines nothing in the outer rings. A note gives
            the number of combined segments.
        unit: What a row represents, for example ``unit="events"``. The word is shown in
            the center and in the notes. Default: "subjects" if each subject has one
            row, otherwise "rows".
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: A column, a group or a value does not exist, a parameter does not
            apply to this figure, or the data do not have the required rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> events = pd.DataFrame({
        ...     "system": ["Skin", "Skin", "Skin", "Heart"],
        ...     "term": ["Rash", "Rash", "Itching", "Palpitations"],
        ... })
        >>> plot = ts.plot.sunburst(events, ["system", "term"], unit="events")
        >>> plot.frame["percent"].tolist()
        [75.0, 25.0, 50.0, 25.0, 25.0]
    """
    data, rings = _read.split_first(data, rings)
    asked = _read.question("sunburst", data, words)
    if isinstance(rings, str) or not isinstance(rings, list | tuple):
        rings = None
    if rings is None or not 2 <= len(rings) <= 3:
        raise InputError('sunburst(): write two or three columns, ["class", "term"].')
    if smallest is None:
        smallest = 0.01 if len(rings) == 2 else 0.02
    known = isinstance(smallest, int | float) and not isinstance(smallest, bool)
    if not known or not 0 <= smallest <= 0.5:
        raise InputError(
            f"smallest=: write a proportion from 0 to 0.5, not {smallest!r}."
        )
    draft = Draft("sunburst", words, asked.data)
    draft.grows = words.get("size") is None
    rows = not asked.same_table or asked.people.twice
    unit = unit or ("rows" if rows else "subjects")
    tree = _Tree(asked, [*rings], smallest, draft, unit)
    groups = groups_of(asked)
    if not groups:
        raise InputError("sunburst(): there is no group in by=.")
    parts = [(name, tree.parts(name, who)) for name, who in groups]
    look = _looks(tree, parts, words.get("colors"))
    entries = [Entry(n, "bar", bar_look(s)) for n, s in look.items()]
    title = asked.data.labels.get(rings[0], "")
    draft.legend(entries, title, named=bool(title))
    picture = _Picture(draft, look, unit, len(rings))
    picture.draw(parts, words.get("size"))
    all_pages = "On all pages combined, " if len(parts) > 1 else ""
    tree.explain(all_pages)
    picture.explain(all_pages)
    return draft.finish(picture.rows, picture.alt())


# ---- counting


@dataclass
class _Part:
    """A piece of a ring, and the pieces outside of it."""

    name: str
    count: int
    inside: list[_Part] = field(default_factory=list)


class _Tree:
    """Divides the rows level by level."""

    def __init__(
        self, asked: Ask, rings: Sequence[str], smallest: float, draft: Draft, unit: str
    ) -> None:
        self.data: Data = asked.data
        self.smallest, self.draft, self.unit = smallest, draft, unit
        self.subject = asked.rows.subject
        self.use = self.subject >= 0
        if len(set(rings)) < len(rings):
            raise InputError("sunburst(): a column is listed twice.")
        self.levels: list[list[tuple[str, Mask]]] = []
        self.fixed = [name in asked.levels for name in rings]
        for name in rings:
            levels = _levels.in_order(asked, self.data, self.data.need(name, "rings"))
            more = unnamed(self.data, name, levels) & self.use if levels else ~self.use
            if levels and more.any():
                who = (  # Without a subject, it counts rows.
                    asked.who(more, records=True)
                    if asked.people.id
                    else many(int(more.sum()), "record")
                )
                draft.note(
                    f"Excluded: {who} with another value of "
                    f"{in_text(self.data.label(name))}."
                )
                self.use = self.use & ~more
            found = [(v.label, v.mask) for v in levels]
            self.levels.append([*found, (UNKNOWN, self.data.codes(name)[0] < 0)])
        self.number = self.data.is_number(rings[0])
        self.joined: dict[str, list[int]] = {}
        """For each page, how many rows are in each small part."""
        self.undivided = 0

    def parts(self, group: str, who: Mask) -> list[_Part]:
        """The pieces of the first ring, for the rows of these subjects."""
        self.group = group
        rows = self.use & who[self.subject]
        self.total = int(rows.sum())
        return self._divide(rows, 0)

    def _divide(self, rows: Mask, ring: int) -> list[_Part]:
        if ring == len(self.levels):
            return []
        found = [(name, rows & mask) for name, mask in self.levels[ring]]
        found = [(name, mask) for name, mask in found if mask.any()]
        if not self.fixed[ring]:
            found.sort(key=lambda f: (f[0] == UNKNOWN, -int(f[1].sum())))
        small = [f for f in found if f[1].sum() < self.smallest * self.total]
        if ring == 0 and len(found) - len(small) > MOST:
            large = [f for f in found if not any(f is s for s in small)]
            large.sort(key=lambda f: -int(f[1].sum()))
            small += large[MOST:]
        if ring and len(small) == len(found):  # "Other" alone would say nothing
            self.undivided += 1
            return []
        if len(small) < 2:  # one alone keeps its name
            small = []
        out = [
            _Part(name, int(mask.sum()), self._divide(mask, ring + 1))
            for name, mask in found
            if not any(name == s[0] for s in small)
        ]
        if small:
            count = sum(int(mask.sum()) for _, mask in small)
            here = self.joined.setdefault(self.group, [])
            here += [int(mask.sum()) for _, mask in small]
            out.append(_Part(OTHER, count))
        return out

    def explain(self, all_pages: str) -> None:
        if self.joined:
            pages = [
                f"{len(n)} small segments with {sum(n)} {self.unit}"
                + f" ({group})" * bool(group)
                for group, n in self.joined.items()
            ]
            self.draft.note(f"{OTHER} = {', '.join(pages)}.")
        if self.undivided:
            verb = "is" if self.undivided == 1 else "are"
            self.draft.note(
                f"{all_pages}{many(self.undivided, 'segment')} {verb} not subdivided "
                f"because all parts are below {100 * self.smallest:g}% of the "
                "total."
            )


def _looks(
    tree: _Tree, parts: Sequence[tuple[str, list[_Part]]], said: Any
) -> dict[str, Style]:
    """A color for each piece of the first ring, the same on all pages."""
    there = {p.name for _, top in parts for p in top}
    names = [n for n, _ in tree.levels[0] if n in there and n != UNKNOWN]
    extra = [n for n in (OTHER, UNKNOWN) if n in there and n not in names]
    if not tree.fixed[0]:
        size = {n: 0 for n in names}
        for _, top in parts:
            for p in top:
                if p.name in size:
                    size[p.name] += p.count
        if any(_levels.severity(n) is None for n in names):
            names.sort(key=lambda n: -size[n])
    mine = check_colors(said, [*names, *extra])
    split = _read.Split("", "", names, np.empty(0, np.int64), tree.number)
    out = _levels.styles_of(_levels.kind_of(split), names, mine) if names else {}
    grey = {OTHER: "#C9CED6", UNKNOWN: "#F4F5F6"}
    return out | {n: Style(EDGE, mine.get(n, grey[n]), "-", "circle") for n in extra}


# ---- drawing


@dataclass
class _Label:
    """A name beside the outer ring."""

    text: str
    count: int
    angle: float
    y: float = 0.0
    high: float = LINE


class _Picture:
    def __init__(
        self, draft: Draft, look: Mapping[str, Style], unit: str, rings: int
    ) -> None:
        self.draft, self.look, self.unit = draft, look, unit
        self.radius = RINGS[rings]
        self.last = rings - 1
        self.away = AWAY
        self.rows: list[dict[str, Any]] = []
        self.heads: list[str] = []
        self.silent = 0
        """Pieces without a name or number."""

    def draw(self, parts: Sequence[tuple[str, list[_Part]]], size: Any) -> None:
        """A page for each group.

        The first piece begins at the top. If then a line to a name would run over the
        rings, all of them begin a little further on.
        """
        plans = []
        for group, top in parts:
            labels: list[_Label] = []
            total = sum(p.count for p in top)
            plans.append(
                (group, total, self._pieces(group, top, total, labels), labels)
            )
        turn = 0.0
        if self._lines(plans, turn)[0]:
            free = room(self.draft) / 2 - self.radius[-1] - 110
            self.away = float(np.clip(free, AWAY, FAR))
            turns = [2 * np.pi * i / TURNS for i in range(TURNS)]
            turn = min(turns, key=lambda t: self._lines(plans, t))
        for group, total, pieces, labels in plans:
            turned = [(r, a + turn, b + turn, *more) for r, a, b, *more in pieces]
            self._page(group, total, turned, labels, turn, size)

    def _lines(self, plans: Sequence[Any], turn: float) -> tuple[float, float]:
        """How far the lines run over the rings, and how long they are."""
        names = [
            one
            for *_, labels in plans
            for side in self._sides(labels, turn)[0]
            for one in side
        ]
        long = sum(
            float(np.hypot(*np.diff(self._line(v)[1:], axis=0)[0])) for v in names
        )
        return round(sum(self._over(v) for v in names), 3), long

    def _sides(
        self, labels: list[_Label], turn: float, half: float = 0.0
    ) -> tuple[list[list[_Label]], float]:
        """The names at both sides with their places, and their height."""
        turned = [
            _Label(v.text, v.count, (v.angle + turn) % (2 * np.pi)) for v in labels
        ]
        sides = [
            [v for v in turned if (np.sin(v.angle) >= 0) == right]
            for right in (True, False)
        ]
        round_ = 2 * self.radius[-1]
        for side in sides:
            self._name(side, round_)
        high = max(round_, *(sum(v.high for v in s) for s in sides)) + 6
        for side in sides:
            side.sort(key=lambda v: -np.cos(v.angle))
            self._place(side, half or high / 2)
        return sides, high

    def _page(
        self, group: str, total: int, pieces: Sequence[Any], labels: list[_Label],
        turn: float, size: Any,
    ) -> None:  # fmt: skip
        high = self._sides(labels, turn)[1]
        head = 2 * LINE if group else 0.0
        whole = fit_height(self.draft, high + head, size)
        sides = self._sides(labels, turn, (whole - head) / 2)[0]
        ax = sheet(self.draft, whole)
        middle = (room(self.draft) / 2, (whole - head) / 2)
        unit = self.unit
        if total == 1 and " " not in unit:
            unit = unit.removesuffix("s")
        text = f"{total} {unit}"
        if group:
            write(
                ax, f"{shorter(group, 400, bold=True)}", middle[0], whole - LINE / 2,
                weight="bold",
            )  # fmt: skip
            self.heads.append(f"{group}: {text}")
        else:
            self.heads.append(text)
        write(ax, str(total), middle[0], middle[1] + LINE / 2, weight="bold")
        unit = shorter(unit, 1.7 * self.radius[0], SMALL)
        write(ax, unit, middle[0], middle[1] - LINE / 2, size=SMALL)
        for ring, start, end, part, first in pieces:
            self._piece(ax, middle, ring, start, end, part, first)
        for side in sides:
            self._beside(ax, middle, side)

    def _pieces(
        self, group: str, top: list[_Part], total: int, labels: list[_Label]
    ) -> list[tuple[int, float, float, _Part, str]]:
        """Where each piece begins and ends, clockwise from the top, ring by ring."""
        out: list[tuple[int, float, float, _Part, str]] = []
        now = [(p, p.name, "") for p in top]
        starts = {"": 0.0}
        for ring in range(self.last + 1):
            following = []
            next_starts: dict[str, float] = {}
            for part, first, parent in now:
                start = starts[parent]
                end = start + 2 * np.pi * part.count / total
                starts[parent] = end
                path = f"{parent}\0{part.name}"
                next_starts[path] = start
                out.append((ring, start, end, part, first))
                self.rows.append(
                    {
                        "group": group, "ring": ring + 1,
                        "inside": parent.lstrip("\0").replace("\0", ", "),
                        "name": part.name, "count": part.count,
                        "percent": 100 * part.count / total,
                    }
                )  # fmt: skip
                if ring == self.last:
                    labels.append(_Label(part.name, part.count, (start + end) / 2))
                following += [(p, first, path) for p in part.inside]
            now, starts = following, next_starts
        return out

    def _piece(
        self, ax: Any, middle: tuple[float, float], ring: int, start: float,
        end: float, part: _Part, first: str,
    ) -> None:  # fmt: skip
        from matplotlib.patches import Wedge

        inner, outer = self.radius[ring], self.radius[ring + 1]
        style = self.look[first]
        color = _lighter(style.fill, 0.36 * ring)
        look: dict[str, Any] = {"facecolor": color, "edgecolor": EDGE, "lw": 0.5}
        if ring == 0 and style.hatch:
            look["hatch"] = style.hatch
        # The angles of matplotlib begin at the right and go the other way round.
        wedge = Wedge(
            middle, outer, 90 - np.degrees(end), 90 - np.degrees(start),
            width=outer - inner, **look,
        )  # fmt: skip
        percent = f"{part.name}: {part.count} {self.unit}"
        self.draft.tag(ax.add_patch(wedge), "parts", percent)
        self.draft.count("parts", 1)
        if ring == self.last:
            return
        angle, far = (start + end) / 2, (inner + outer) / 2
        long = (end - start) * far
        place = (middle[0] + far * np.sin(angle), middle[1] + far * np.cos(angle))
        ink: dict[str, Any] = {"color": ink_on(color)}
        if ring == 0:
            text = str(part.count)
            if style.hatch:
                ink["bbox"] = {"facecolor": color, "lw": 0, "pad": 0.8}
            if long > wide(text) + 3 and long > SIZE:
                write(ax, text, *place, **ink)
            else:
                self.silent += 1
            return
        lines = int(long * inner / far / (1.15 * SIZE))
        if not lines:
            self.silent += 1
            return
        # Along the radius, and never upside down.
        turn = 90 - np.degrees(angle) + (0 if np.sin(angle) >= 0 else 180)
        text = _in_lines(part.name, f" ({part.count})", outer - inner - 6, lines)
        write(
            ax, text, *place, rotation=turn, rotation_mode="anchor", va="center",
            linespacing=1.05, multialignment="center", **ink,
        )  # fmt: skip

    def _name(self, labels: list[_Label], high: float) -> None:
        """Two lines for long names when all of them have room, else one."""
        have = room(self.draft) / 2 - self.radius[-1] - self.away - 1
        for most in (2, 1):
            texts = [_in_lines(v.text, f" ({v.count})", have, most) for v in labels]
            tall = [LINE + 1.1 * SIZE * t.count("\n") for t in texts]
            if sum(tall) <= high:
                break
        for one, text, tall_ in zip(labels, texts, tall, strict=True):
            one.text, one.high = text, tall_

    def _place(self, labels: list[_Label], half: float) -> None:
        """Each name as close to its piece as the names above and below it allow.

        ``half``: from the middle to the edge of the sheet.
        """
        # Where the first name would stand if only this one had a wish. Names whose
        # wishes disagree meet at the mean of them.
        blocks: list[list[float]] = []
        above, far = 0.0, 0.0
        for one in labels:
            far += (above + one.high) / 2
            above = one.high
            blocks.append([(self.radius[-1] + 7) * float(np.cos(one.angle)) + far, 1])
            while len(blocks) > 1 and blocks[-1][0] > blocks[-2][0]:
                (a, n), (b, m) = blocks[-2:]
                blocks[-2:] = [[(a * n + b * m) / (n + m), n + m]]
        first = [place for place, many in blocks for _ in range(int(many))]
        least = far + above / 2 - half
        far = above = 0.0
        for one, place in zip(labels, first, strict=True):
            far += (above + one.high) / 2
            above = one.high
            one.y = min(max(place, least), half) - far

    def _line(self, one: _Label) -> np.ndarray:
        """From the piece to its name, seen from the middle of the rings."""
        outer = self.radius[-1]
        way = np.array([np.sin(one.angle), np.cos(one.angle)])
        side = 1 if way[0] >= 0 else -1
        end = (side * (outer + self.away - 3), one.y)
        return np.array([outer * way, (outer + 5) * way, end])

    def _over(self, one: _Label) -> float:
        """How deep the line to this name cuts into the rings."""
        _, start, end = self._line(one)
        way = end - start
        share = float(np.clip(-start @ way / (way @ way), 0, 1))
        near = float(np.hypot(*(start + share * way)))
        return max(self.radius[-1] + 1 - near, 0.0)

    def _beside(
        self, ax: Any, middle: tuple[float, float], labels: list[_Label]
    ) -> None:
        """Names left or right of the circle, each with a thin line to its piece."""
        for one in labels:
            line = self._line(one) + middle
            ax.plot(*line.T, color=SOFT, lw=0.5, zorder=0.5, clip_on=False)
            right = np.sin(one.angle) >= 0
            where = "left" if right else "right"
            write(
                ax, one.text, line[-1][0] + (3 if right else -3), line[-1][1], ha=where,
                va="center", multialignment=where, linespacing=1.05,
            )  # fmt: skip

    def explain(self, all_pages: str) -> None:
        if self.silent:
            verb = "is" if self.silent == 1 else "are"
            self.draft.note(
                f"{all_pages}{many(self.silent, 'inner segment')} {verb} too thin to "
                "be labeled."
            )

    def alt(self) -> str:
        first = [r for r in self.rows if r["ring"] == 1]
        parts = ", ".join(f"{r['name']} {r['percent']:.0f}%" for r in first[:12])
        return f"Rings of parts. {'; '.join(self.heads)}. First ring: {parts}"


def _in_lines(name: str, end: str, width: float, most: int) -> str:
    """The name in at most so many lines, and its number behind it."""
    lines = [""]
    for word in name.split(" "):
        more = f"{lines[-1]} {word}".strip()
        if lines[-1] and wide(more) > width and len(lines) < most:
            lines.append(word)
        else:
            lines[-1] = more
    if wide(lines[-1] + end) > width and len(lines) < most:
        lines.append(end.strip())
    else:
        lines[-1] = shorter(lines[-1], width - wide(end)) + end
    return "\n".join([*(shorter(t, width) for t in lines[:-1]), lines[-1]])


def _lighter(color: str, share: float) -> str:
    """Mixed with so much white."""
    from matplotlib.colors import to_hex, to_rgb

    red, green, blue = (v + (1 - v) * share for v in to_rgb(color))
    return str(to_hex((red, green, blue)))
