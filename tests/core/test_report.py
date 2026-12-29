"""What goes from a table to ``tabular_report``."""

import pandas as pd
import pytest
import tabular_report as tr

import tabular_summary as ts

PEOPLE = pd.DataFrame(
    {
        "arm": ["Low", "Low", "High", "High", "Low", "High"],
        "sex": ["F", "M", "F", "M", "F", "M"],
        "age": [61, 70, 58, 66, 59, 72],
    }
)


def headings(table):
    """Each heading of the report, with the columns below it."""

    def read(parts):
        return [p if isinstance(p, str) else (p.label, read(p.parts)) for p in parts]

    return read(tr.Report(table)._says.spanners)


def test_every_heading_of_two_groups_reaches_the_report():
    table = ts.summary(
        PEOPLE, ["age"], by=["arm", "sex"], levels={"arm": ["Low", "High"]}
    )
    found = headings(table)
    assert [label for label, _ in found] == ["Low", "High"]
    assert [len(own) for _, own in found] == [2, 2]


def test_two_levels_of_headings_stay_inside_each_other():
    table = ts.summary(PEOPLE, ["age"], by=["arm", "sex"], across="stats").stats(
        ["n", "mean"]
    )
    found = headings(table)
    assert [label for label, _ in found] == ["High", "Low"]
    for _, inner in found:
        assert [label.split("\n")[0] for label, _ in inner] == ["F", "M"]
        assert all(len(own) == 2 for _, own in inner)


def test_a_table_without_headings_has_none():
    assert headings(ts.summary(PEOPLE, ["age"], by="arm")) == []


def test_headings_print_above_their_columns():
    table = ts.summary(PEOPLE, ["age"], by=["arm", "sex"]).stats("mean")
    text = tr.Report(table)._repr_html_()
    assert text.index("High") < text.index("Low") < text.index(">F")
    assert text.count('colspan="2"') >= 2


def test_a_page_never_ends_on_a_heading_and_the_next_one_repeats_it(tmp_path):
    many = pd.DataFrame({"id": range(60), "arm": "A", "x": range(60)})
    events = many.assign(
        kind=["First"] * 40 + ["Second"] * 20, term=[f"Term {i:02}" for i in range(60)]
    )
    table = ts.counts(
        events, {"kind": "Class", "term": "Term"}, by="arm", id="id", out_of=many
    )
    tr.Report(table).save(tmp_path / "t.pdf")
    first, *others = pages(tmp_path / "t.pdf")
    assert others
    for text in others:
        assert "(continued)" in text or "Second" in text
    for text in (first, *others):
        body = [x for x in text.splitlines() if x.strip()]
        assert not body[-1].strip().startswith(("First", "Second"))


def pages(path):
    import pdfplumber

    with pdfplumber.open(path) as pdf:
        return [page.extract_text() for page in pdf.pages]


def test_a_short_name_stays_on_one_line_above_narrow_numbers():
    drugs = PEOPLE.assign(arm=PEOPLE["arm"].map({"Low": "Drug 50", "High": "Drug 100"}))
    table = ts.summary(drugs, ["sex"], by="arm").stats(categories="n")
    labels = [str(label) for _, label in tr.Report(table)._says.columns]
    assert labels[1:] == ["Drug\u00a050", "Drug\u00a0100"]
    long = PEOPLE.assign(arm="A treatment with a long name")
    table = ts.summary(long, ["sex"], by="arm")
    assert "\u00a0" not in str(tr.Report(table)._says.columns)


def test_numbers_under_a_heading_line_up_like_all_others():
    table = ts.summary(PEOPLE, ["age"], by=["arm", "sex"], across="stats")
    styles = tr.Report(table)._says.styles
    assert any(s.settings.get("align") == "decimal" for s in styles)


def test_the_number_of_subjects_looks_the_same_with_and_without_headings():
    plain = tr.Report(ts.summary(PEOPLE, ["age"], by="arm"))._repr_html_()
    below = tr.Report(ts.summary(PEOPLE, ["age"], by="arm", across="stats"))
    assert "N\u00a0=\u00a03" in plain
    assert "N = 3" in below._repr_html_()


def test_the_interval_in_a_heading_never_breaks():
    table = ts.summary(PEOPLE, "sex", by="arm").compare("Low", "odds ratio (ci)")
    headings = [str(label) for _, label in tr.Report(table)._says.columns]
    assert any("(95%\u00a0CI)" in h for h in headings), headings


def test_an_interval_alone_does_not_push_the_counts_apart():
    table = ts.summary(PEOPLE, "sex", by="arm").stats(categories=["n (%)", "ci"])
    assert "1 (33.3)" in str(table) and "( 6.1, 79.2)" in str(table)


def test_the_first_heading_is_not_broken_above_short_rows(tmp_path):
    weights = pd.DataFrame(
        {"arm": ["A", "B"] * 4, "week": [1] * 4 + [2] * 4, "id": [1, 2, 3, 4] * 2}
    ).assign(weight=range(8))
    table = ts.over_time(
        weights, {"weight": "Weight (g)"}, time="week", by="arm", id="id"
    ).stats("mean (sd)")
    tr.Report(table).save(tmp_path / "t.pdf")
    assert "Weight (g), mean (SD)" in pages(tmp_path / "t.pdf")[0].replace(
        "\u00a0", " "
    )


def test_a_long_table_shows_in_pages_in_a_notebook():
    many = pd.DataFrame({"id": range(150), "arm": ["A", "B"] * 75})
    events = many.assign(term=[f"Term {i:03}" for i in range(150)])
    table = ts.counts(events, "term", by="arm", id="id", out_of=many)
    assert "Page 3, rows 101 to 150" in table._repr_html_()
    assert "Page 5, rows 121 to 150" in tr.Report(table).view(rows=30)._repr_html_()
    whole = tr.Report(table).view(rows="all")._repr_html_()
    assert "Page 1" not in whole and "Term 149" in whole
    with pytest.raises(AttributeError, match=r"write tr.Report\(table\).view"):
        table.view(rows="all")


def test_short_blocks_stay_whole_and_long_ones_leave_no_row_alone():
    from tabular_summary._great_tables import _pieces

    assert _pieces([0, 1, 1, 1, 0, 1, 1]) == [0, 0, 0, 0, 1, 1, 1]
    assert _pieces([0, 1, 2, 2, 1, 2, 2]) == [0, 0, 0, 0, 1, 1, 1]
    # a heading with eight rows: heading and two, four alone, the last two
    assert _pieces([0] + [1] * 8) == [0, 0, 0, 1, 2, 3, 4, 5, 5]
    assert _pieces([0] * 3) == [0, 0, 0]
    assert _pieces([]) == []


def test_the_statistics_of_a_visit_are_never_on_two_pages(tmp_path):
    visits = pd.DataFrame(
        [(i, f"Week {w}", w + i) for w in range(1, 30) for i in range(4)],
        columns=["id", "week", "x"],
    )
    table = ts.over_time(visits, "x", time="week", id="id")
    file = tmp_path / "t.pdf"
    tr.Report(table).save(file)
    texts = pages(file)
    assert len(texts) > 2
    for text in texts:
        assert text.count("Week ") == text.count("Min, Max") == text.count("Median")
