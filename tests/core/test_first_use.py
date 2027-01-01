"""What a new user met: tables that were wrong in silence, and messages of no help."""

from __future__ import annotations

import doctest
from types import FunctionType
from typing import Any

import pytest

import tabsummary as ts

# ---- a test needs groups and lines that do not share subjects


# ---- an empty group


# ---- notes that say what they are about


# ---- levels= the wrong way round


# ---- yes or no


# ---- names


# ---- the help


PUBLIC = [
    (f"{module.__name__}.{name}", function)
    for module in (ts, ts.plot)
    for name in module.__all__
    if isinstance(function := getattr(module, name), FunctionType)
]


@pytest.mark.parametrize(("name", "function"), PUBLIC, ids=[n for n, _ in PUBLIC])
def test_every_function_has_an_example_that_is_true(name: str, function: Any) -> None:
    help_text = doctest.DocTestFinder(recurse=False).find(function, name, globs={})
    done = [doctest.DocTestRunner().run(one) for one in help_text]
    assert sum(one.attempted for one in done) >= 2
    assert sum(one.failed for one in done) == 0
