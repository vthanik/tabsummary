"""The same table for great_tables and for tabular_report."""

import re
from html import unescape

import pandas as pd
import pytest
import tabular_report as tr
from make import EVENTS, PEOPLE, both

import tabular_summary as ts

SUBJECTS = ts.subject_data(PEOPLE, id="id", by="arm")
SPACES = re.compile(r"[\s\u00a0\u2007\u2008\u2002-\u200a]+")


def plain(text: str) -> str:
    return SPACES.sub(" ", unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def lines(html: str, part: str) -> list[list[str]]:
    """The cells of each row in ``thead``, ``tbody`` or ``tfoot``."""
    inside = re.search(rf"<{part}[ >].*?</{part}>", html, re.S)
    rows = re.findall(r"<tr.*?</tr>", inside.group(0), re.S) if inside else []
    return [
        [plain(c) for c in re.findall(r"<t[hd][ >].*?</t[hd]>", r, re.S)] for r in rows
    ]


def page(found) -> str:
    """The page of tabular_report, with small letters: some tables are wide."""
    html = str(found.__tabular_report__().page(font_size=7)._repr_html_())
    return html.replace("\u00a0", " ")


def printed(found) -> list[list[str]]:
    """The rows of the frame: what the user sees, without spaces."""
    frame = found.frame.drop(columns="indent_level")
    return [[plain(c) for c in r] for r in frame.astype(str).values.tolist()]


def tables():
    return {
        "summary": SUBJECTS.summary(
            {"age": "Age", "sex": "Sex", "grade": "Grade"}, total=True
        ),
        "tests": SUBJECTS.summary({"age": "Age", "sex": "Sex"}).p_values(),
        "counts": SUBJECTS.counts(EVENTS, ["group", "term"], top_rows={"Any": "any"}),
        "grades": SUBJECTS.counts(EVENTS, ["term", "grade"], across="levels"),
        "nobody": SUBJECTS.counts(EVENTS.iloc[:0], "term"),
    }


@pytest.mark.parametrize("name", list(tables()))
def test_gt_has_the_same_rows_in_the_same_order(name):
    found = tables()[name]
    html = found.gt().as_raw_html()
    assert lines(html, "tbody") == printed(found)
    notes = plain(" ".join(c for r in lines(html, "tfoot") for c in r))
    assert notes == plain(" ".join(found.notes))


@pytest.mark.parametrize("name", list(tables()))
def test_the_report_has_the_same_rows_in_the_same_order(name):
    found = tables()[name]
    html = page(found)
    body = [r for r in lines(html, "tbody") if any(r)]
    assert [r for r in body if len(r) > 1] == printed(found)
    assert all(plain(note) in plain(html) for note in found.notes)


def test_headings_with_the_count_below():
    html = SUBJECTS.summary("sex", total=True).gt().as_raw_html()
    assert lines(html, "thead")[-1] == ["", "A N = 4", "B N = 4", "Total N = 8"]


def test_two_levels_of_headings():
    found = SUBJECTS.summary("sex", by=["arm", "smoker"])
    top, bottom = lines(found.gt().as_raw_html(), "thead")
    assert [c for c in top if c] == ["A", "B"]
    assert [re.sub(" N = .*", "", c) for c in bottom if c] == ["Yes", "No"] * 2
    html = page(found)
    texts = [c for r in lines(html, "thead") for c in r if c]
    assert texts[:2] == ["A", "B"]


def test_the_same_heading_below_two_others_is_not_joined():
    more = pd.concat([PEOPLE.assign(week=w) for w in ("Week 1", "Week 2")])
    found = ts.counts(more, ["sex", "smoker"], by=["arm", "week"], across="levels")
    found = found.stats(categories="n")
    for html in (found.gt().as_raw_html(), page(found)):
        texts = [c for r in lines(html, "thead") for c in r]
        for week in ("Week 1", "Week 2"):
            assert sum(c.startswith(week) for c in texts) == 2


def test_neighbours_with_one_name_below_two_headings_are_not_joined():
    one = PEOPLE.assign(week="Week 1")
    found = ts.counts(one, ["sex", "grade"], by=["arm", "week"], across="levels")
    texts = [c for r in lines(found.gt().as_raw_html(), "thead") for c in r]
    assert sum(c.startswith("Week 1") for c in texts) == 2


def test_rows_are_indented():
    html = SUBJECTS.summary({"sex": "Sex"}).gt().as_raw_html()
    first, second = re.findall(r"<tr>.*?</tr>", html, re.S)[-3:-1]
    assert "padding-left" not in first.split("</td>")[0]
    assert "padding-left: 1.6em" in second.split("</td>")[0]


def test_signs_of_html_are_text():
    odd = PEOPLE.assign(
        arm=PEOPLE["arm"].map({"A": "<b>A</b>", "B": "B & C"}),
        sex=PEOPLE["sex"].map({"F": "<18", "M": "a > b"}),
    )
    found = ts.summary(odd, {"sex": "S < T"}, by="arm")
    for html in (found.gt().as_raw_html(), page(found)):
        assert "<b>A</b>" not in html
        assert "&lt;18" in html and "S &lt; T" in html
        assert "B &amp; C" in html.replace("\u00a0", " ") and "&amp;amp;" not in html


def test_a_group_may_have_the_name_of_our_own_column():
    for name in ("label", "indent_level", "line", "row_label"):
        odd = PEOPLE.assign(arm=PEOPLE["arm"].replace("A", name))
        found = ts.summary(odd, "sex", by="arm")
        assert name in " ".join(lines(found.gt().as_raw_html(), "thead")[-1])
        assert name in page(found)


def test_a_notebook_shows_the_table():
    found = SUBJECTS.summary("sex")
    assert lines(found._repr_html_(), "tbody") == printed(found)


def test_more_steps_of_great_tables_follow():
    html = SUBJECTS.summary("sex").gt().tab_header(title="Sex by arm").as_raw_html()
    assert "Sex by arm" in html


def test_a_report_takes_the_table_as_it_is(tmp_path):
    found = tables()["summary"]
    path = tmp_path / "t.html"
    tr.Report(found).title("Table 1").save(path)
    text = path.read_text()
    assert "Table 1" in text and "Mean (SD)" in text


def test_polars_gives_the_same_page():
    pages = [
        lines(ts.summary(people, "sex", by="arm").gt().as_raw_html(), "tbody")
        for people in both(PEOPLE).values()
    ]
    assert pages[0] == pages[1]
