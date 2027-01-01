"""The last note, which explains ``NE`` and other short forms."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

HEADS = ("Abbreviations: ", "Abbreviation: ")
"""For several and for one."""
SHORT_FORMS = (
    "ANCOVA", "ANOVA", "AUC", "CI", "CV", "HR", "IQR", "MMRM", "OR", "Q1", "Q3", "ROC",
    "RR", "SD", "SE",
)  # fmt: skip
"""The short forms that our own words can hold."""


def line(found: Mapping[str, str]) -> str:
    """From A to Z, and ``n`` before ``N``."""
    order = sorted(found, key=lambda k: (k.lower(), k.swapcase()))
    head = HEADS[len(order) == 1]
    return f"{head}{'; '.join(f'{k}, {found[k]}' for k in order)}." if found else ""


def read_line(text: str) -> dict[str, str]:
    """The short forms of a finished line, with their meaning."""
    said = [one.partition(", ") for one in text.partition(": ")[2][:-1].split("; ")]
    return {short: long for short, _, long in said}


_STATISTIC = r"(?i:mean|median|difference|geometric|±)[^.;]*(?<!\w)"
_DRAWN = {
    "CI": r"% CI(?!\w)",
    "CV": _STATISTIC + "CV",
    "IQR": _STATISTIC + "IQR",
    "Q1": _STATISTIC + "Q1",
    "Q3": _STATISTIC + "Q3",
    "SD": _STATISTIC + "SD",
    "SE": _STATISTIC + "SE",
}
"""How they stand in a figure. A response can have the name SD: stable disease."""


def of_figure(texts: Iterable[str], notes: Iterable[str]) -> str:
    """The line for the texts of a figure. ``notes``: also that of its table."""
    notes, texts = list(notes), {" ".join(text.split()) for text in texts}
    known: dict[str, str] = {}
    for note in (n for n in notes if n.startswith(HEADS)):
        known |= read_line(note)
    notes = [n for n in notes if not n.startswith(HEADS)]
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
