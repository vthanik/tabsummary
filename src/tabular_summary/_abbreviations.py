"""The last note, which explains CI, SD and other short forms."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Any

from ._errors import InputError, nearest

if TYPE_CHECKING:
    from ._board import Board, Row
    from ._steps import Look

HEAD = "Abbreviations: "
KNOWN = {
    "ANCOVA": "analysis of covariance",
    "ANOVA": "analysis of variance",
    "AUC": "area under the curve",
    "CI": "confidence interval",
    "CV": "coefficient of variation",
    "IQR": "interquartile range",
    "MMRM": "mixed model for repeated measures",
    "Q1": "first quartile",
    "Q3": "third quartile",
    "ROC": "receiver operating characteristic",
    "SD": "standard deviation",
    "SE": "standard error",
}
"""Those that the package itself prints."""


def check(said: Any) -> dict[str, str] | bool:
    """What the user wrote in ``.abbreviations()``."""
    if isinstance(said, bool):
        return said
    if not isinstance(said, Mapping) or not said:
        raise InputError(
            ".abbreviations(): write the short form and its meaning: "
            '{"AE": "adverse event"}. Or False for no line of abbreviations.'
        )
    for short, long in said.items():
        if not isinstance(short, str) or not short.strip():
            raise InputError(f".abbreviations(): {short!r} must be a text.")
        if long is not None and not isinstance(long, str):
            raise InputError(f".abbreviations(): the meaning of {short!r} is a text.")
    return {short: long or "" for short, long in said.items()}


def line(found: Mapping[str, str]) -> str:
    """From A to Z, and ``n`` before ``N``."""
    order = sorted(found, key=lambda k: (k.lower(), k.swapcase()))
    return f"{HEAD}{'; '.join(f'{k}, {found[k]}' for k in order)}." if found else ""


def holds(short: str, texts: Iterable[str]) -> bool:
    word = re.compile(rf"(?<!\w){re.escape(short)}(?!\w)")
    return any(word.search(text) for text in texts)


def among(
    texts: list[str], meanings: Mapping[str, str], notes: Iterable[str]
) -> dict[str, str]:
    """Those in the texts that no note explains in another way."""
    explained = {note.partition(" = ")[0] for note in notes if " = " in note}
    seen = [*texts, *notes]
    return {
        k: v
        for k, v in meanings.items()
        if v and k not in explained and holds(k, texts if len(k) == 1 else seen)
    }


_STATISTIC = r"(?i:mean|median|difference|geometric|±)[^.;]*(?<!\w)"
_DRAWN = {
    "CI": r"% CI(?!\w)",
    "CV": _STATISTIC + "CV",
    "IQR": _STATISTIC + "IQR",
    "Q1": _STATISTIC + "Q1",
    "Q3": _STATISTIC + "Q3",
    "SD": _STATISTIC + "SD",
    "SE": _STATISTIC + "SE",
    "n": r"^n$|(?<!\w)n( = \d| \(|/N)|/ ?n(?!\w)",
    "N": r"(?<!\w)N = \d|/ ?N(?!\w)",
}
"""How they stand in a figure. A response can have the name SD: stable disease."""


def of_figure(texts: Iterable[str], notes: Iterable[str]) -> str:
    """The line for the texts of a figure. ``notes``: also that of its table."""
    notes, texts = list(notes), {" ".join(text.split()) for text in texts}
    known = dict(KNOWN)
    for note in (n for n in notes if n.startswith(HEAD)):
        for one in note.removeprefix(HEAD).rstrip(".").split("; "):
            short, _, long = one.partition(", ")
            known.setdefault(short, long)
    notes = [n for n in notes if not n.startswith(HEAD)]
    many = len({t for t in texts if re.search(_DRAWN["N"], t)}) > 1
    known["n"] = "number of subjects"
    known["N"] = f"number of subjects{' in the group' if many else ''}"
    # A note can explain it already: "n = subjects with both values."
    said = re.compile(r"(?:^|\. )(\w+) = (?!\d)")
    explained = {short for note in notes for short in said.findall(note)}
    return line(
        {
            short: long
            for short, long in known.items()
            if short not in explained
            and any(
                re.search(_DRAWN.get(short, rf"(?<!\w){re.escape(short)}(?!\w)"), t)
                for t in (*texts, *notes)
            )
        }
    )


def _texts(board: Board) -> list[str]:
    """All texts, without values of the data: a country can have the name SE."""
    out = [board.stub, *board.heads]
    for row in board.rows:
        if row.kind not in ("level", "outer", "block", "missing"):
            out.append(_without_own(row))
        out += _SIZE_BEHIND.findall(row.label)
        out += row.cells.values()
    for column in board.columns:
        named = column.group is not None and column.label in column.group.names
        out += [*column.spanners, *([] if named else [column.label])]
        if column.count is not None:
            out.append(board.count_text.replace("{n}", "1"))
    return out


_SIZE_BEHIND = re.compile(r"\(N = \d+\)$")
_OF_NUMBERS = re.compile(r"(?i)mean|median|difference|geometric|±")


def _without_own(row: Row) -> str:
    """The label of a row without the words of the user: "No response (SD, PD)"."""
    if not row.said or _OF_NUMBERS.search(row.said):
        return row.label
    return row.label.removeprefix(row.said)


def _n_alone(board: Board) -> set[str]:
    """What an ``n`` without a percent counts in ``ts.summary``."""
    heads = [board.stub, *board.heads]
    heads += [
        c.label for c in board.columns if not (c.group and c.label in c.group.names)
    ]
    beside = any(re.fullmatch(r"n|(.*, )n", text) for text in heads)
    turned = board.look.groups_in_rows is not None and "%" not in heads
    out = set()
    for row in board.rows:
        kind = row.source.kind if row.source else ""
        if row.kind == "known" or ((beside or _N.search(row.label)) and row.cells):
            of_value = row.kind == "known" or kind == "numbers" or turned
            out.add("value" if of_value else "share")
    return out


_N = re.compile(r"(?<!\w)n(?! ?[(/%])(?!\w)")


def _size(board: Board, name: str) -> str:
    """What ``n`` counts in this kind of table."""
    if name == "crosstab" and any(c.label == "n" for c in board.columns):
        return "number of subjects in the row"  # total={"first column": "n"}
    if name in ("counts", "crosstab"):
        return "number of subjects in the category"
    if name == "model":
        return "number of subjects in the model"
    if name not in ("summary", "over_time", "describe"):
        return "number of subjects"
    texts = [board.stub, *board.heads, *(row.label for row in board.rows)]
    share = any(re.search(r"(?<!\w)n (\(%|/)", t) for t in texts)
    value = any(_N.search(t) for t in texts)
    if name == "summary":
        alone = _n_alone(board)
        value, share = "value" in alone, share or "share" in alone
    if share and value:
        return "number of subjects with a value, or in the category"
    return f"number of subjects {'in the category' if share else 'with a value'}"


def _denominator(board: Board, where: str) -> str:
    """What ``N`` is. As a statistic it is what 100% is, which can be another number."""
    whole = f"number of subjects{where}"
    names = [board.stub, *board.heads, *(row.label for row in board.rows)]
    names += [c.label for c in board.columns if c.group is None or c.label == "N"]
    other = any(
        note.startswith("Percentages are based on subjects") for note in board.notes
    )
    if "N" not in names or not other:
        return whole
    if any(c.count is not None for c in board.columns) and board.count_text:
        return f"{whole}, or in the denominator"
    return "number of subjects in the denominator"


def add(board: Board, look: Look, own_from: int, name: str) -> None:
    """Explain the abbreviations of this table."""
    meanings = {**KNOWN, **board.short}
    rows = any(note.startswith("N = number of") for note in board.notes)
    if not rows:
        if name != "from_numbers":  # only the user knows what those numbers are
            meanings["n"] = _size(board, name)
        alone = len({c.group.key for c in board.columns if c.group}) < 2
        alone = alone and board.look.groups_in_rows is None
        meanings["N"] = _denominator(board, "" if alone else " in the group")
    texts, wanted = _texts(board), True
    own: dict[str, str] = {}
    for i, step in enumerate(look.steps):
        if step.kind != "abbreviations":
            continue
        wanted = step.what is not False
        if isinstance(step.what, bool):
            continue
        said = dict(step.what)
        for short in said:
            if i >= own_from and not in_table(board, short):
                raise InputError(
                    f".abbreviations(): {short!r} is not in this table. "
                    + nearest(short, among(texts, meanings, board.notes), "It has")
                )
        own |= said
        meanings |= said
    # What the user explains can also be a value of the data.
    found = among(texts, meanings, board.notes) | among(_all(board), own, board.notes)
    board.short = found if wanted and board.explains else {}


def add_new(board: Board) -> None:
    """Explain what a new text of the user brings into a finished table."""
    if board.explains:
        meanings = {**KNOWN, "n": "number of subjects", **board.short}
        board.short = among(_texts(board), meanings, board.notes) | board.short


def in_table(board: Board, short: str) -> bool:
    return holds(short, _all(board))


def _all(board: Board) -> list[str]:
    labels = [t for c in board.columns for t in (c.label, *c.spanners)]
    return [*_texts(board), *(row.label for row in board.rows), *labels, *board.notes]
