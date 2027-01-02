"""The docs use the words of the package as they are now, and no earlier one.

Looked at: the pages, the skill, the README, and the text at the top of each example.
Left out: the blocks that show an error, and what the skill lists as a mistake.

Not seen: a word that also means something else, such as ``at=`` or ``low=``. A block
that runs finds those.
"""

import ast
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
PAGES = [
    *(ROOT / "docs").rglob("*.md"), *(ROOT / "skills").rglob("*.md"),
    ROOT / "README.md",
]  # fmt: skip
PROGRAMS = [*(ROOT / "docs/examples").rglob("*.py")]
OLD = [
    # words that were constants or that another word replaced
    r"\bts\.(?:ROW|N|STATS|VARIABLES|FREQUENCY|EVENTS|ALPHABET|START|NONMISSING)\b",
    r'\bid="(?:row|row_total)"', r'"(?:with a record|non-missing|alphabet)"',
    r"\bpercent_of\b", r"\bsections=", r"`sections`", r"\bheading=", r"\bseparate=",
    r"\bown_column=", r"\.(?:column|section|level|row_group)_(?:headings|labels)\(",
    r"\.texts\(", r"\.intervals\(", r"\.add_part\(", r"\.add_heading\(",
    r"\.end_part\(", r"blank_lines\(below", r"column_headers\(row_labels",
    r'(?<!axis\()\blabel=""', r"(?<!lines\()\bmissing=[\[{]", r"\bone_minus\b",
    r"\bcorrect_for\b", r"\bleft_out=", r"\bshow_in=", r"\bbest_cut=", r"\badjust_p\b",
    r"\bsmallest=", r"\bmost=", r"\bnamed=", r"\btake=", r"\brelative_to=",
    r'(?<![\w"])to=["\[]', r"\bout_of=",
    # a name of the data stands in sort_by= and denominator_by=, a rule in the others
    r'\bsort="(?!frequency|events|alphabetical|start|missing|sets|size|subjects)',
    r'\bdenominator="(?!column_n|with_value|with_record|row_total)',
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
    'id="row"', 'id="row_total"', 'percent_of="row"', 'sort="Placebo"', "ts.STATS",
    'denominator="AGE"', "`sections`", '.column_headings(a="b")', "own_column=True",
    "separate=True", 'label=""', '.texts({"Mean (SD)": "Average"})', "one_minus=True",
    '.level_labels(own_column=True)', 'to="Placebo"', 'missing={"AGE": [999]}',
    '.column_headers(row_labels="Term")',
])  # fmt: skip
def test_the_search_finds_an_old_word(old: str) -> None:
    assert any(re.search(pattern, old) for pattern in OLD)


@pytest.mark.parametrize("new", [
    'id="USUBJID"', 'denominator="row_total"', 'sort="frequency"', 'sort_by="Placebo"',
    '.lines(missing="join")', 'pd.DataFrame({"to": [1]}, low="to")', "`missing`",
])  # fmt: skip
def test_the_search_leaves_a_word_of_today_alone(new: str) -> None:
    assert not any(re.search(pattern, new) for pattern in OLD)


def test_every_name_in_the_docs_exists() -> None:
    """Also in sentences, tables and blocks that do not run."""
    tool = [sys.executable, str(ROOT / "tools/check_names.py")]
    done = subprocess.run(tool, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
