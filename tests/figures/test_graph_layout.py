"""The page with the names of all parts says what the package can do."""

from __future__ import annotations

import ast
import inspect
import sys
from pathlib import Path

import pytest

import tabsummary as ts
from tabsummary.plot._nouns import NOUNS

sys.path.append(str(Path(__file__).parents[2] / "tools"))
import graph_layout


def test_every_noun_is_in_the_drawing_but_the_rare_ones():
    _, used = graph_layout.drawings()
    assert {*NOUNS} - {*used} == {"x2_axis", "y2_axis"}


@pytest.mark.parametrize("code", graph_layout.CODE.values())
def test_every_program_is_a_real_call(code):
    call = ast.parse(code, mode="eval").body
    method = inspect.signature(getattr(ts.plot.Figure, call.func.id))
    method.bind(None, *call.args, **{k.arg: k.value for k in call.keywords})


def test_every_part_that_has_a_method_names_it():
    shown = graph_layout.graph_names(lambda name: f"#{name}")
    for key in NOUNS:
        if hasattr(ts.plot.Figure, key):
            assert key in graph_layout.CODE or key.endswith("_axis"), key
    assert shown.count("\n") == len(NOUNS) + 1
