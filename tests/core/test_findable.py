"""The descriptions of the pages, which search engines and assistants read."""

import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).parents[2] / "tools"))
import findable


def test_a_page_is_described_by_its_first_words():
    long = "One. " * 60
    for text, want in {
        "```python\nx = 1\n```\n\nUse `ts.x` for [A](a.md).": "Use ts.x for A.",
        "| a |\n|---|\n\n!!! note\n\n    No.\n\nYes.": "Yes.",
        "Write this:\n\n```\nx\n```": "Write this.",
        "MADE-table-END\n\nAfter it.": "After it.",
        long: ("One. " * 40).strip(),
        "word " * 90: "word " * 39 + "word ...",
    }.items():
        assert findable.first_words(text) == want


def test_its_own_description_wins_and_all_pages_are_listed(tmp_path):
    (tmp_path / "guide").mkdir()
    (tmp_path / "index.md").write_text('---\ntitle: T\n---\n\n# Start\n\nSay "hi".\n')
    mine = "---\ndescription: Mine.\n---\n\n# `A` page\n\nNot this.\n"
    (tmp_path / "guide/a.md").write_text(mine)
    pages = findable.describe(tmp_path)
    assert pages == {
        "guide/a.md": ("A page", "Mine."),
        "index.md": ("Start", 'Say "hi".'),
    }
    assert (tmp_path / "guide/a.md").read_text() == mine
    front = '---\ntitle: T\ndescription: "Say \\"hi\\"."\n---\n'
    assert (tmp_path / "index.md").read_text().startswith(front)
    words = findable.llms("x", "Short.", "https://e/", pages)
    assert words.startswith(
        "# x\n\n> Short.\n\n## Start\n\n- [Start](https://e/index.html)"
    )
    assert "- [A page](https://e/guide/a.html): Mine." in words


def test_a_page_without_words_needs_a_description(tmp_path):
    (tmp_path / "a.md").write_text("# A\n\n| a |\n|---|\n")
    with pytest.raises(SystemExit, match="write a description"):
        findable.describe(tmp_path)
