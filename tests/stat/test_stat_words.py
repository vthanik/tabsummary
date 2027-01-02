"""The words in the docstrings of ts.stat are those of the pages.

What no test here sees: a private function with an old word, and the error messages.
"""

from __future__ import annotations

import importlib.util
import inspect
import re
from pathlib import Path
from typing import Any

import pytest

import tabsummary as ts

TOOL = Path(__file__).parents[2] / "tools" / "stat_words.py"
OLD = re.compile(r"\bshares?\b", re.IGNORECASE)
CODE = re.compile(r"``.*?``", re.DOTALL)


def docstrings() -> dict[str, str]:
    """Of every public function and class, and of the methods of a class."""
    out = {}
    for name in ts.stat.__all__:
        thing = getattr(ts.stat, name)
        inside = vars(thing).items() if inspect.isclass(thing) else ()
        public = [(k, v) for k, v in inside if not k.startswith("_")]
        for key, one in [(name, thing), *((f"{name}.{k}", v) for k, v in public)]:
            out[key] = inspect.getdoc(one) or ""
    return out


def words() -> Any:
    spec = importlib.util.spec_from_file_location("stat_words", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_docstrings_say_proportion() -> None:
    found = docstrings()
    assert "Kosorok" in found["survival_quantile_difference"]
    assert [k for k, v in found.items() if OLD.search(CODE.sub("", v))] == []


@pytest.mark.parametrize("part", ["SHARED", "OWN", "MODELS"])
def test_the_words_of_the_parameters_say_proportion(part: str) -> None:
    found = getattr(words(), part)
    assert found
    assert [k for k, v in found.items() if OLD.search(str(v))] == []


def test_the_words_of_reference_fit_every_function_that_has_it() -> None:
    """Before, they named ``group``, which is ``treated`` in four functions."""
    assert "`group`" not in words().SHARED["reference"]
