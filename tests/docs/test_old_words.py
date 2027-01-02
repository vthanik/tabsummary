"""The docs write our own words as ``ts.ROW``, and no longer as a text.

Looked at: the pages, the skill, the README, and the text at the top of each example.
Left out: the blocks that show an error, and what the skill lists as a mistake.

Not seen: ``"row"``, ``"events"`` and ``"start"`` without their parameter, because they
are also columns and statistics, and the code of the examples. ``test_printed.py`` runs
it.
"""

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
PAGES = [
    *(ROOT / "docs").rglob("*.md"), *(ROOT / "skills").rglob("*.md"),
    ROOT / "README.md",
]  # fmt: skip
PROGRAMS = [*(ROOT / "docs/examples").rglob("*.py")]
OLD = [
    r'\bid="row"', r'\bpercent_of="(?:row|N)"', r'\bsort="(?:events|start)"',
    r'"(?:statistics|with a record|non-missing|frequency|alphabet)"',
    r'(?<!across=)"variables"(?!`: all p-values)',
    r"\bheading=", r"\.(?:column|section)_headings\(", r"\.add_part\(",
    r"\.add_heading\(", r"\.end_part\(", r"blank_lines\(below",
    r'(?<!axis\()\blabel=""', r"\bseparate=", r'(?:section|row)_labels\("',
    r'row_labels\(levels=',
    r'\.texts\(\{"(?:Mean|Median|Geometric mean|n \(%\))',
]  # fmt: skip


def told(path: Path) -> str:
    """What a person reads there."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".py":
        return ast.get_docstring(ast.parse(text)) or ""
    text = re.sub(r"```\{\.python \.error\}.*?```", "", text, flags=re.S)
    text, mark, mistakes = text.partition("| Mistake | Write |")
    return text + mark + re.sub(r"^\| `.*?` \|", "", mistakes, flags=re.M)


@pytest.mark.parametrize("path", [*PAGES, *PROGRAMS], ids=lambda p: p.name)
def test_no_old_word(path: Path) -> None:
    found = [m[0] for old in OLD for m in re.finditer(old, told(path))]
    assert not found


@pytest.mark.parametrize("old", [
    'id="row"', 'percent_of="row"', 'percent_of="with a record"', 'sort="frequency"',
    'columns="statistics"', 'columns=["TRT01A", "variables"]', "heading=False",
    '.column_headings(a="b")', '.section_labels("column")', "separate=True", 'label=""',
    '.texts({"Mean (SD)": "Average"})', '.row_labels(levels="column")',
])  # fmt: skip
def test_the_search_finds_an_old_word(old: str) -> None:
    assert any(re.search(pattern, old) for pattern in OLD)
