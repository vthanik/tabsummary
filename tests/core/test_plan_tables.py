"""The tables that the plan shows, number by number, and whole tables counted again.

The expected numbers are those printed in the plan (SAS, R, or counted by hand). The
second half counts whole tables again with plain pandas.
"""

import ast
import io
import re
import tokenize
from pathlib import Path

import tabsummary as ts

# ---- section 1


# ---- section 2: the table of an article, checked in R


# ---- section 3


# ---- section 6: the tables 1 to 10


# ---- counted again with plain pandas


# ---- no names of a standard


def test_the_code_knows_no_names_of_a_standard():
    """They are examples in the help, never a column that is read."""
    known = re.compile(
        r"[\"']?(USUBJID|SUBJID|TRT\w*|AVAL\w*|AVISIT\w*|PARAM(CD|N)?|CHG|PCHG|BASE"
        r"|CNSR|AE[A-Z]{3,}|SAFFL|ITTFL|ANL01FL|ADSL|ADAE|ANRIND|BNRIND)[\"']?"
    )
    files = list(Path(ts.__file__).parent.rglob("*.py"))
    assert len(files) > 20
    found = [
        f"{path.name}:{token.start[0]}: {token.string}"
        for path in files
        for token in tokenize.generate_tokens(io.StringIO(path.read_text()).readline)
        if token.type in (tokenize.NAME, tokenize.STRING)
        and known.fullmatch(token.string)
    ]
    assert found == []


def test_messages_use_words_of_everyday():
    """A reader of an article never saw ``AVAL``. Only the help shows trial data.

    An example is a name in quotes, so a word such as ``PROC MEANS N`` is no hit.
    """
    known = re.compile(
        r"""["'](USUBJID|SUBJID|TRT\w+|AVAL\w*|AVISIT\w*|VISIT|PARAM(CD|N)?|P?CHG|BASE"""
        r"""|CNSR|AE[A-Z]{3,}|A(ST|EN)?DY|\w+FL|[AB]NRIND|DTH\w+|RESP|SITEID|SEX|AGE\w*"""
        r"""|RACE|A1HI)\b|\bad(sl|ae|lb|tte|vs|cm|pp)\b"""
    )
    root = Path(ts.__file__).parent
    found = []
    for path in root.rglob("*.py"):
        nodes = [*ast.walk(ast.parse(path.read_text()))]
        help_texts = {id(n.value) for n in nodes if isinstance(n, ast.Expr)}
        # The help of the parameters that all figures share is written once, here.
        for n in nodes:
            if isinstance(n, ast.AnnAssign | ast.Assign) and n.value:
                names = n.targets if isinstance(n, ast.Assign) else [n.target]
                if {getattr(one, "id", "") for one in names} & {"SAYS", "SOME"}:
                    help_texts |= {id(one) for one in ast.walk(n.value)}
        found += [
            f"{path.relative_to(root)}:{n.lineno}: {n.value}"
            for n in nodes
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
            if id(n) not in help_texts and known.search(n.value)
        ]
    assert found == []
