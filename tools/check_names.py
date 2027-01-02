"""Stop if the documentation names something that the package does not have.

``python tools/check_names.py``. The blocks of a page run when the site is built, so
this looks at the rest of the pages, the README and the skill: the code inside a
sentence or a table, and the blocks that do not run. Both packages use this file: change
it in both.
"""

from __future__ import annotations

import ast
import contextlib
import importlib
import inspect
import re
import sys
import typing
from collections.abc import Iterator
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[1]
NAMES = {"tabsummary", "tabreport"}
OTHERS = {"attrs", "drop_duplicates", "dtype", "keep_default_na", "size", "validate"}
OTHERS |= {"dt", "infer_schema"}
"""Words of pandas and Polars that the pages name."""
OTHERS |= {"correct", "type", "geometric_mean", "args", "words"}
"""Words of R, statistics in `.precision()`, and names of a program."""
ENDINGS = {
    "csv", "docx", "html", "jpg", "json", "md", "otf", "parquet", "pdf", "png", "py",
    "rtf", "svg", "tex", "ttc", "ttf", "xlsx", "xpt",
}  # fmt: skip


def package(name: str) -> Any:
    """The package, or None if it is not installed."""
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError:
        return None


THERE = {"ts": package("tabsummary"), "tr": package("tabreport")}


def words_of(homes: list[Any]) -> dict[str, set[str]]:
    """Functions and methods with their parameters, also of what a function returns."""
    found: dict[str, set[str]] = {}
    seen: set[Any] = set()
    todo = [(name, getattr(home, name)) for home in homes for name in home.__all__]
    while todo:
        name, one = todo.pop()
        if inspect.isclass(one):
            if one in seen or one.__module__.split(".")[0] not in NAMES:
                continue
            seen.add(one)
            todo += [(n, getattr(one, n)) for n in dir(one) if n[0] != "_"]
            todo += [(n, None) for n in re.findall(r"``\.(\w+)``", one.__doc__ or "")]
            one = one.__init__
        one = one.fget if isinstance(one, property) else one
        keys = found.setdefault(name, set())
        if inspect.isfunction(one):
            for key, kind in inspect.signature(one).parameters.items():
                keys |= {key, *(["**"] if kind.kind is kind.VAR_KEYWORD else [])}
            with contextlib.suppress(NameError):  # a type only for the type checker
                todo.append(("", typing.get_type_hints(one).get("return")))
    return found


def wrong_in(code: str, known: dict[str, set[str]]) -> Iterator[str]:
    """What does not exist in a piece of code."""
    for short, names in re.findall(r"(?<![\w.])(ts|tr)((?:\.[a-zA-Z]\w*)+)", code):
        home = THERE[short]
        for name in names[1:].split("."):
            if home is None or not (inspect.ismodule(home) or inspect.isclass(home)):
                break
            if not hasattr(home, name):
                yield f"{short}{names}"
            home = getattr(home, name, None)
    texts = re.compile(r'"[^"]*"' + r"|'[^']*'")
    for name in re.findall(r"(?:^|(?<=[\s)]))\.([a-z]\w*)", texts.sub("''", code)):
        if name not in {*known, *OTHERS, *ENDINGS} and not name.endswith("_"):
            yield f".{name}"
    part = re.match(r"[a-z]\w*=(?!=)", code)  # a part of a call, such as `id=ts.ROW`
    try:
        tree = ast.parse(f"x({code})" if part else "x" * (code[0] == ".") + code)
    except SyntaxError:
        tree = ast.Module([], [])
    if part:
        every = set().union(*known.values(), OTHERS)
        keys = re.findall(r"(?<![\w.])([a-z]\w*)=(?!=)", texts.sub("''", code))
        yield from (f"{key}=" for key in keys if key not in every)
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Attribute):
            continue
        takes = known.get(call.func.attr, set())
        if takes and "**" not in takes:
            keys = {key.arg for key in call.keywords if key.arg}
            yield from (f".{call.func.attr}({key}=)" for key in sorted(keys - takes))


def pieces(text: str) -> Iterator[tuple[int, str]]:
    """The code in the sentences and the blocks that do not run, with their lines."""
    fence = re.compile(r"^( *)```([^\n]*)\n(.*?)^\1```$", re.M | re.S)
    for block in fence.finditer(text):
        if ".skip" in block[2]:
            yield text.count("\n", 0, block.start()) + 1, inspect.cleandoc(block[3])
    rest = fence.sub(lambda block: "\n" * block[0].count("\n"), text)
    mistakes = False
    for number, line in enumerate(rest.split("\n"), 1):
        mistakes = line.startswith("|") and (mistakes or line.startswith("| Mistake"))
        if mistakes:  # The first cell shows what not to write.
            line = line.split(" | ", 1)[-1]
        for code in re.findall(r"(?<!`)`([^`]+)`(?!`)", line):
            yield number, code


def main() -> None:
    homes = [one for one in THERE.values() if one]
    homes += [
        getattr(one, n) for one in homes for n in ("plot", "stat") if hasattr(one, n)
    ]
    known = words_of(homes)
    bad = []
    for page in sorted([ROOT / "README.md", *(ROOT / "docs").rglob("*.md"),
                        *(ROOT / "skills").rglob("*.md")]):  # fmt: skip
        for line, code in pieces(page.read_text("utf-8")):
            bad += [
                f"{page.relative_to(ROOT)}:{line}: {one}"
                for one in wrong_in(code, known)
            ]
    if bad:
        sys.exit("\n".join([*bad, f"{len(bad)} names do not exist in the package"]))
    print("All names exist")


if __name__ == "__main__":
    main()
