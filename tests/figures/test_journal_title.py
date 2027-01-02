"""In the theme "journal" the title stands below the figure, on one line."""

import pandas as pd
import pytest

import tabsummary as ts
from tabsummary.plot._measure import plain

AGES = pd.DataFrame({"arm": ["Drug", "Placebo"] * 6, "age": range(40, 52)})


def texts(figure, part):
    page = figure._layout_of()
    return [t for t in page.texts if t.part == part]


def lowest(figure):
    return min(t.y for t in figure._layout_of().texts if t.part not in
               ("title", "add_footnote"))  # fmt: skip


@pytest.fixture
def box():
    return ts.plot.boxplot(AGES, "age", by="arm").add_footnote("One line.")


def test_a_journal_title_stands_below_on_one_line(box):
    figure = box.theme("journal").title("Figure 2", "Age of the patients")
    (title,) = texts(figure, "title")
    assert plain(title.line) == "Figure 2. Age of the patients"
    assert [(run.text, run.bold) for run in title.line] == [
        ("Figure 2. ", True),
        ("Age of the patients", False),
    ]
    assert title.font.bold is False
    notes = texts(figure, "add_footnote")
    assert max(t.y for t in notes) < title.y < lowest(figure)


def test_a_clinical_title_stays_above_on_two_lines(box):
    titles = texts(box.title("Figure 2", "Age of the patients"), "title")
    assert [plain(t.line) for t in titles] == ["Figure 2", "Age of the patients"]
    assert all(t.font.bold and t.y > lowest(box) for t in titles)


def test_a_long_journal_title_needs_more_lines(box):
    words = "Age of the patients at the first visit of the trial " * 4
    figure = box.theme("journal").title("Figure 2.", words.strip(), "In 2025")
    first, *rest = texts(figure, "title")
    assert plain(first.line).startswith("Figure 2. Age of")
    assert len(rest) > 1 and plain(rest[-1].line) == "In 2025"
    page = figure._layout_of()
    assert all(t.x + width_of(t) <= page.width for t in (first, *rest))


def width_of(text):
    from tabsummary.plot._measure import width

    return width(text.line, text.font)


def test_a_figure_of_a_journal_without_footnotes_keeps_its_title(box):
    figure = box.theme("journal").title("Figure 2", "Age")
    hidden = figure.add_footnote(visible=False)
    assert len(texts(hidden, "title")) == 1
    assert not texts(hidden, "add_footnote")
    assert not texts(figure.title(visible=False), "title")


def test_a_journal_title_can_be_bold_as_a_whole(box):
    figure = box.theme("journal").title("Figure 2", "Age", bold=True)
    (title,) = texts(figure, "title")
    assert title.font.bold


def test_the_letters_of_combined_figures_stay_above_them(box):
    one = box.theme("journal")
    both = ts.plot.combine([one.title("A"), one.title("B")])
    pages = [part.page for part in both._sheet()[1]]
    for page, letter in zip(pages, "AB", strict=True):
        (title,) = [t for t in page.texts if t.part == "title"]
        others = [t.y for t in page.texts if t.part != "title"]
        assert plain(title.line) == letter
        assert title.font.bold and title.y > max(others)


@pytest.mark.parametrize(
    ("lines", "printed"),
    [
        (("", "Age"), ["Age"]),
        (("Figure 1", ""), ["Figure 1"]),
        (("Is this Figure 1?", "Age"), ["Is this Figure 1? Age"]),
        (("Figure 1:", "Age"), ["Figure 1. Age"]),
        (("Look at Figure 1!", "Age"), ["Look at Figure 1! Age"]),
        (("Figure 1…", "Age"), ["Figure 1… Age"]),
        ((" ", "Age"), ["Age"]),
    ],
)
def test_a_journal_title_with_an_empty_line_or_its_own_sign(box, lines, printed):
    figure = box.theme("journal").title(*lines)
    assert [plain(t.line).strip() for t in texts(figure, "title")] == printed


def test_a_report_prints_a_journal_figure_as_a_journal_does(box):
    import tabreport as tr

    figure = box.theme("journal").title("Figure 1", "Age")
    (page,) = tr.Report(figure)._ready()[0].pages()
    assert not page.titles
    below = ["".join(p.text for p in row.cells[0].text) for row in page.body]
    assert "Figure 1. Age" in below
    (page,) = tr.Report(figure).theme("clinical")._ready()[0].pages()
    assert len(page.titles) == 2


@pytest.mark.parametrize("way", ["theme", "font"])
def test_a_report_takes_the_font_of_a_journal_figure(box, way):
    import tabreport as tr

    figure = box.title("Figure 1", "Age")
    if way == "theme":
        figure = figure.theme(tr.Theme("journal").font("Arial", fontsize=8))
    else:
        figure = figure.theme("journal").font("Arial", fontsize=8)
    (page,) = tr.Report(figure)._ready()[0].pages()
    (own,) = (
        tr.Report(figure)
        .theme(tr.Theme("journal").font("Arial", fontsize=8))
        ._ready()[0]
        .pages()
    )
    assert page == own
