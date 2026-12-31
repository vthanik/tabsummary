"""The labels of columns inside the sentence of a note."""

from __future__ import annotations

import re

from ._data import Data

PERSONS = {
    "Karnofsky", "Child", "Pugh", "Gleason", "Hodgkin", "Likert", "Barthel", "Apgar",
    "Charlson", "Hamilton", "Montgomery", "Beck", "Fridericia", "Bazett", "Alzheimer",
    "Crohn", "Parkinson",
}  # fmt: skip
WORD = re.compile(r"\b(?:[A-Z][a-z]{2,}|At|By|In|Of|On|Or|To)\b")


def in_text(label: str) -> str:
    """A label in the middle of a sentence: ``Highest Grade`` as ``highest grade``.

    ``ALT``, ``HbA1c`` and the names of scores by a person stay as they are.
    """
    return WORD.sub(lambda m: m[0] if m[0] in PERSONS else m[0].lower(), label)


def is_code(data: Data, name: str) -> bool:
    """Has the column a name such as ``TRT01A``, and no label?"""
    return name.isupper() and data.label(name) == name


def with_missing(data: Data, name: str) -> str:
    """``"with missing causality"``: the label of the column.

    A code such as ``AEREL`` says nothing to a reader. Without a label it is not
    named; the note stands beside the text of the user anyway.
    """
    if is_code(data, name):
        return "with a missing value"
    return f"with missing {in_text(data.label(name))}"
