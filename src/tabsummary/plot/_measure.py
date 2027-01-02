"""How wide a text is, and where its lines end. All in points."""

from __future__ import annotations

import functools
import re
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from typing import Any

FONTS = ("Arial", "Liberation Sans", "Helvetica", "DejaVu Sans")
LINE = 1.25
"""From one line of a text to the next, in letters."""
UP, DOWN = 0.74, 0.21
"""How far letters reach above and below their base line."""
SCRIPT = 0.68
"""Size of a raised or lowered letter."""
RAISED = {"super": 0.36, "sub": -0.14}


@dataclass(frozen=True)
class Font:
    """The letters of one part of a figure."""

    size: float = 8.0
    bold: bool = False
    names: tuple[str, ...] = FONTS
    color: str = "#1A1A1A"
    italic: bool = False
    underline: bool = False

    @property
    def line(self) -> float:
        """Height of a line."""
        return LINE * self.size


@dataclass(frozen=True)
class Run:
    """A part of a line with one look."""

    text: str
    script: str = ""
    """``"super"`` or ``"sub"``."""
    bold: bool = False
    italic: bool = False


Line = tuple[Run, ...]


@contextmanager
def settings(names: Sequence[str] = FONTS) -> Iterator[None]:
    """Nothing that the user set in matplotlib changes our figures, or theirs."""
    from matplotlib import rc_context

    look: Any = _look() | {"font.sans-serif": families(names)}
    with rc_context(look):
        yield


@functools.cache
def _look() -> dict[str, Any]:
    from matplotlib import rcParamsDefault

    ours = (
        "axes.", "xtick.", "ytick.", "font.", "text.", "lines.", "patch.", "figure.",
        "savefig.", "svg.", "pdf.", "hatch.", "mathtext.", "path.", "grid.",
    )  # fmt: skip
    plain = {
        k: v for k, v in rcParamsDefault.items()
        if k.startswith(ours) and k != "savefig.directory"
    }  # fmt: skip
    return plain | {
        "font.family": "sans-serif", "hatch.linewidth": 0.6, "pdf.fonttype": 42,
        "svg.fonttype": "none", "svg.hashsalt": "tabsummary", "text.hinting": "none",
        "figure.max_open_warning": 0,
    }  # fmt: skip


@functools.cache
def installed() -> frozenset[str]:
    from matplotlib.font_manager import fontManager

    return frozenset(f.name for f in fontManager.ttflist)


@functools.cache
def _known() -> tuple[str, ...]:
    return tuple(f for f in FONTS if f in installed())


def families(names: Sequence[str]) -> list[str]:
    """The fonts that this computer has. matplotlib warns about any other."""
    return [*(n for n in names if n in installed()), *_known()]


@functools.lru_cache(20_000)
def _wide(text: str, bold: bool, italic: bool, names: tuple[str, ...]) -> float:
    """Of a text in letters of 100 points."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.path import Path
    from matplotlib.textpath import text_to_path

    font = FontProperties(
        family=families(names), weight="bold" if bold else "normal",
        style="italic" if italic else "normal",
    )  # fmt: skip

    def size(text: str) -> float:
        # Not TextPath: it reads "$" as the user's settings of matplotlib say.
        corners, codes = text_to_path.get_text_path(font, text, ismath=False)
        return float(Path(corners, codes).get_extents().width)

    # A letter at each end, because spaces at the ends have no width of their own.
    return size(f"|{text}|") - size("||")


def width(text: str | Line, font: Font) -> float:
    """Of one line."""
    if isinstance(text, str):
        return _wide(text, font.bold, font.italic, font.names) * font.size / 100
    return sum(
        _wide(r.text, font.bold or r.bold, font.italic or r.italic, font.names)
        * font.size * (SCRIPT if r.script else 1) / 100
        for r in text
    )  # fmt: skip


def lines(text: str, font: Font, room: float | None = None) -> list[Line]:
    """The lines of a text, none wider than ``room`` if its words allow it.

    ``(95% CI)`` stays on one line. `tabreport.markdown` keeps its raised letters.
    """
    out: list[Line] = []
    for part in _runs(text):
        out += [part] if room is None else _wrapped(part, font, room)
    return out


def numbered(number: str, text: str, font: Font, room: float) -> list[Line]:
    """``Figure 1. Age of the patients``, with the number in bold letters."""
    first, *rest = _runs(text)
    runs = (replace(run, bold=True) for run in _runs(number)[0])
    out = _wrapped(_joined([*runs, Run(" ", bold=True), *first]), font, room)
    return [*out, *(line for part in rest for line in _wrapped(part, font, room))]


def _runs(text: str) -> list[Line]:
    """One entry for each line that the user wrote."""
    if type(text) is str:
        return [(Run(line),) for line in text.split("\n")]
    from tabreport._text import pieces

    out: list[list[Run]] = [[]]
    for piece in pieces(text, "a text of the figure"):
        look = piece.look
        for i, part in enumerate(piece.text.split("\n")):
            if i:
                out.append([])
            if part:
                out[-1].append(
                    Run(part, piece.script or "", bool(look and look.bold),
                        bool(look and look.italic))
                )  # fmt: skip
    return [tuple(line) for line in out]


_WORD = re.compile(r"(?:\([^()]{1,17}\)|\S)+")


def _wrapped(line: Line, font: Font, room: float) -> list[Line]:
    if width(line, font) <= room:
        return [line]
    words: list[list[Run]] = []  # a word can have parts: H, 2, O
    open_ = False
    for run in line:
        parts = [p for p in re.split(r"(\s+)", run.text) if p]
        if len(line) == 1:
            parts = []
            for word in _WORD.findall(run.text):
                own = [word] if width(word, font) <= room else word.split()
                parts += [p for one in own for p in (one, " ")]
        for part in parts:
            if part.isspace():
                open_ = False
            elif open_:
                words[-1].append(replace(run, text=part))
            else:
                words.append([replace(run, text=part)])
                open_ = True
    out: list[list[Run]] = [[]]
    for word in words:
        more = [*out[-1], *([Run(" ")] if out[-1] else []), *word]
        if out[-1] and width(tuple(more), font) > room:
            out.append(word)
        else:
            out[-1] = more
    return [_joined(one) for one in out]


def _joined(line: Sequence[Run]) -> Line:
    """Runs of the same look are one, so that spaces and letters fit together."""
    out: list[Run] = []
    for run in line:
        if out and replace(out[-1], text="") == replace(run, text=""):
            out[-1] = replace(run, text=out[-1].text + run.text)
        else:
            out.append(run)
    return tuple(out)


def plain(line: Line) -> str:
    return "".join(run.text for run in line)
