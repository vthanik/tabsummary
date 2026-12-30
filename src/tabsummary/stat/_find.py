"""``ts.stat.find()``: search a statistic by any name that you know."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import Any, overload

from ._catalogue import Entry

ALIKE = (
    {"percent", "percentage", "share", "proportion", "%"},
    {"mean", "average"},
    {"compare", "comparison", "differ", "difference", "versus", "vs"},
    {"two", "2", "both", "pair"},
    {"interval", "ci", "confidence", "limit"},
    {"group", "arm", "treatment"},
    {"survival", "curve", "time-to-event"},
    {"visit", "repeated", "longitudinal"},
    {"adjust", "adjusted", "covariate", "predictor"},
    {"stratum", "strata", "stratified"},
    {"paired", "matched", "within"},
    {"count", "number"},
)
"""Words that mean the same in a search."""
EMPTY = {
    "a", "an", "the", "of", "for", "to", "in", "is", "are", "do", "does", "how", "what",
    "which", "and", "or", "with", "between", "my", "i", "test", "proc", "by", "from",
    "it", "one", "on", "at", "be", "can", "than", "same",
}  # fmt: skip
SHOWN = 8


class Found(Sequence[Entry]):
    """What fits, the best first. Print it."""

    def __init__(self, text: str, entries: Iterable[Entry], more: int = 0) -> None:
        self._text, self._entries, self._more = text, tuple(entries), more

    @overload
    def __getitem__(self, i: int) -> Entry: ...
    @overload
    def __getitem__(self, i: slice) -> Sequence[Entry]: ...
    def __getitem__(self, i: Any) -> Any:
        return self._entries[i]

    def __len__(self) -> int:
        return len(self._entries)

    def __repr__(self) -> str:
        if not self._entries:
            return (
                f"Nothing fits {self._text!r}. Try another word, for example "
                "'percent', 'PROC FREQ' or 'wilcox.test'. ts.stat.find() lists "
                "everything."
            )
        if len(self._entries) > SHOWN:
            width = max(len(e.name) for e in self._entries)
            lines = [f"{_name(e).ljust(width)}  {e.question}" for e in self._entries]
            return "\n".join(
                [*lines, "", "ts.stat.find() with one of these names shows its calls."]
            )
        out = [_paragraph(e) for e in self._entries]
        if self._more:
            out.append(f"{self._more} more fit. Write more words to see fewer.")
        return "\n\n".join(out)


OWN = {"cmh": "CMH test", "mcnemar": "McNemar test", "icc": "ICC", "roc": "ROC curve"}
"""Names that are not written as other words."""


def _name(entry: Entry) -> str:
    name = OWN.get(entry.name) or entry.name.replace("_", " ")
    return name if len(name.split()[0]) == 1 else name[:1].upper() + name[1:]


def _paragraph(entry: Entry) -> str:
    lines = [f"{_name(entry)}: {entry.question}"]
    pairs = (
        ("in a table", entry.in_table), ("direct", entry.direct),
        ("SAS", entry.sas), ("R", entry.r),
    )  # fmt: skip
    return "\n".join([*lines, *(f"  {k:<12}{v}" for k, v in pairs if v)])


def find(text: str = "") -> Found:
    """Search for a statistic by a word, a question, or its name in SAS or R.

    ``find("PROC FREQ")``, ``find("wilcoxon")``, ``find("t.test")``, ``find("compare
    two percents")``. Each answer says what the statistic is for, how to get it in a
    table, and how to call it directly. Without a text: the whole list.
    """
    from .. import stat

    entries: tuple[Entry, ...] = stat.CATALOGUE
    text = str(text).strip()
    if not text:
        return Found("", entries)
    scores = [(_named(text, e), _score(text, e), e) for e in entries]
    named = [(s, e) for by_name, s, e in scores if by_name]
    if named:
        named.sort(key=lambda pair: -pair[0])
        return Found(text, [e for _, e in named])
    best = max((s for _, s, _ in scores), default=0.0)
    if best <= 0:
        return Found(text, ())
    good = [(s, e) for _, s, e in scores if s >= 0.5 * best]
    good.sort(key=lambda pair: -pair[0])
    return Found(text, [e for _, e in good[:SHOWN]], len(good[SHOWN:]))


def _named(text: str, entry: Entry) -> bool:
    """Is the text a name in SAS or R, and is it here?"""
    low = " ".join(text.lower().split()).rstrip("; ()")
    if low.startswith("proc "):
        return _is_part(low, entry.sas.lower(), r"\w")
    return bool(re.search(r"\w[.:]+\w", low)) and _is_part(
        low, entry.r.lower(), r"[\w.]"
    )


def _score(text: str, entry: Entry) -> float:
    low = " ".join(text.lower().replace(".", " ").split()).removeprefix("ts stat ")
    direct = re.findall(r"ts\.stat\.(\w+)", entry.direct)
    words = _words(low)
    if not words:
        return 0.0
    fields = (
        (5.0, " ".join([entry.name, *direct, *entry.words])),
        (3.0, entry.question),
        (2.0, f"{entry.sas} {entry.r}"),
        (1.0, entry.in_table),
    )
    known = [(weight, _words(field.lower(), False)) for weight, field in fields]
    total, hits = 0.0, 0
    for word in words:
        same = {_stem(w) for s in ALIKE if word in {_stem(x) for x in s} for w in s}
        found = 0.0
        for weight, have in known:
            if word in have:
                found = max(found, weight)
            elif same & have:
                found = max(found, 0.6 * weight)
            elif len(word) > 3 and any(h.startswith(word) for h in have):
                found = max(found, 0.5 * weight)
        total += found
        hits += found > 0
    # All words of the question count more than one word that fits well.
    score = total * (hits / len(words)) ** 2
    name = low.replace(" ", "_") in [*direct, entry.name.lower().replace(" ", "_")]
    return score * (1.5 if name else 1.0)


def _is_part(text: str, whole: str, letter: str) -> bool:
    return bool(re.search(rf"(?<!{letter}){re.escape(text)}(?!{letter})", whole))


def _words(text: str, only_full: bool = True) -> set[str]:
    raw = re.findall(r"%|[a-z0-9]+(?:-[a-z0-9]+)*", text.replace("_", " "))
    parts = [p for w in raw for p in {w, *w.split("-")}]
    return {_stem(w) for w in parts if not (only_full and w in EMPTY)}


def _stem(word: str) -> str:
    """``percents`` is ``percent``, ``ratios`` is ``ratio``."""
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "is", "us")):
        return word[:-1]
    return word
