"""The skill for AI assistants: every program in it runs, one file after another."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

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
    for number, block in enumerate(code):
        exec(compile(block, f"{path}, program {number}", "exec"), names)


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
