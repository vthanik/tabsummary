"""The skill for AI assistants: every program in it runs, one file after another.

A table is calculated at its first output, so each one is printed too.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
from pathlib import Path

import pytest
import tabreport as tr

import tabsummary as ts

ROOT = Path(__file__).parents[2]
SKILL = ROOT / "skills/tabsummary"
FILES = sorted(path.relative_to(SKILL) for path in SKILL.rglob("*.md"))


@pytest.mark.parametrize("path", FILES, ids=str)
def test_every_program_of_the_skill_runs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, path: Path
) -> None:
    pytest.importorskip("matplotlib")
    shutil.copytree(ROOT / "docs/examples/data", tmp_path / "data")
    monkeypatch.chdir(tmp_path)
    code = re.findall(
        r"^```python\n(.*?)^```", (SKILL / path).read_text("utf-8"), re.S | re.M
    )
    assert code
    names: dict[str, object] = {}
    shown: list[str] = []
    for number, block in enumerate(code):
        where = f"{path}, program {number}"
        for part in ast.parse(block, where).body:
            _run(part, where, names, shown)
    assert all(shown)
    assert shown or ".add_count(" not in "".join(code)


def _run(
    part: ast.stmt, where: str, names: dict[str, object], shown: list[str]
) -> None:
    """Run one statement, and print its value or the table that it names."""
    if isinstance(part, ast.Expr):
        value = eval(compile(ast.Expression(part.value), where, "eval"), names)
    else:
        exec(compile(ast.Module([part], []), where, "exec"), names)
        target = part.targets[0] if isinstance(part, ast.Assign) else None
        value = names[target.id] if isinstance(target, ast.Name) else None
    if isinstance(value, ts.Table | tr.Report):
        shown.append(str(value))


def test_the_skill_names_its_files_and_itself() -> None:
    head = (SKILL / "SKILL.md").read_text("utf-8")
    assert head.startswith(f"---\nname: {SKILL.name}\n")
    assert set(re.findall(r"`(references/\w+\.md)`", head)) == {
        str(path) for path in FILES if path.parent.name == "references"
    }
    about = re.search(r"description: >\n(.*?)\nlicense", head, re.S)
    assert about and len(" ".join(about[1].split())) <= 1024  # the limit of the format
    sold = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text("utf-8"))
    assert SKILL.name in [plugin["name"] for plugin in sold["plugins"]]
