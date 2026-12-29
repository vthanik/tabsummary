"""Every statistic, as a function: ``ts.stat.t_test(a, b)``.

You do not know the name? ``ts.stat.find("PROC FREQ")``, ``ts.stat.find("t.test")`` or
``ts.stat.find("compare two percents")`` lists what fits, and how to get it in a table.

The functions live in the modules of this folder. Each module says in ``__all__`` which
ones are public. Nothing has to be added here: the names are read from the files, and a
module is loaded when somebody uses one of its functions.
"""

from __future__ import annotations

import ast
import re
import sys
from importlib import import_module
from pathlib import Path
from types import ModuleType
from typing import Any

from ._answer import Answer
from ._find import find

_ALL = re.compile(r"^__all__ = (\[.*?\])", re.MULTILINE | re.DOTALL)
_OWN = {"Answer": Answer, "find": find}


def _read_names() -> dict[str, str]:
    """The public names, and the module where each one lives."""
    out: dict[str, str] = {}
    for file in sorted(Path(__file__).parent.glob("*.py")):
        if file.stem.startswith("_"):
            continue
        found = _ALL.search(file.read_text(encoding="utf-8"))
        for name in ast.literal_eval(found[1]) if found else ():
            if out.setdefault(name, file.stem) != file.stem:
                raise ImportError(
                    f"ts.stat.{name} is in {out[name]}.py and in {file.name}."
                )
    return out


_WHERE = _read_names()


def __getattr__(name: str) -> Any:
    if name == "__all__":
        return sorted([*_WHERE, *_OWN])
    if name == "CATALOGUE":
        return tuple(
            entry
            for module in sorted(set(_WHERE.values()))
            for entry in import_module(f"{__name__}.{module}").CATALOGUE
        )
    if name in _WHERE:
        value = getattr(import_module(f"{__name__}.{_WHERE[name]}"), name)
        globals()[name] = value
        return value
    hint = ""
    if not name.startswith("_") and not (Path(__file__).parent / f"{name}.py").exists():
        from .._errors import nearest

        near = nearest(name, _WHERE)
        hint = f" {near if near.startswith('Did') else 'Search with ts.stat.find().'}"
    raise AttributeError(f"ts.stat has no {name!r}.{hint}")


def __dir__() -> list[str]:
    return sorted([*_WHERE, *_OWN])


class _Stat(ModuleType):
    """``ts.stat.mmrm`` is the function, also after the file ``mmrm.py`` was loaded."""

    def __setattr__(self, name: str, value: Any) -> None:
        if isinstance(value, ModuleType) and _WHERE.get(name) == name:
            value = getattr(value, name)
        super().__setattr__(name, value)


sys.modules[__name__].__class__ = _Stat
