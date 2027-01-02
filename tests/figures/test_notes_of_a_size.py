"""A note that depends on the size of a figure comes from the size that is drawn."""

import re
import shutil
import subprocess

import pandas as pd
import pytest
import tabreport as tr

import tabsummary as ts
from tabsummary.plot._measure import plain

SHARES = {"Week 4": (60, 30, 6, 4), "Week 8": (57, 30, 7, 6)}
DATA = pd.DataFrame([
    {"week": week, "answer": answer}
    for week, counts in SHARES.items()
    for answer, n in zip("ABCD", counts, strict=True) for _ in range(n)
])  # fmt: skip
TOTALS = 2
"""Above each bar stands its whole height. These texts are always there."""
SMALL = re.compile(r"(\d+) segments? (?:is|are) too small to be labeled\.")


def bars():
    order = {"answer": [*"ABCD"], "week": [*SHARES]}
    plot = ts.plot.bars(
        DATA, "week", one_row_per_subject=True, stack="answer", levels=order
    )
    return plot.y_axis(limits=(0, 100))


def texts_of(made):
    """The words in a figure of matplotlib."""
    from matplotlib.text import Text

    return [t.get_text() for t in made.findobj(Text) if t.get_text()]


def in_report(plot):
    said = plot.__tabreport__()
    return said["data"], [*said.get("add_footnote", [])]


@pytest.mark.parametrize("height", [1.6, 2.2, 3.0, 6.0])
def test_the_note_counts_the_segments_of_the_figure_that_is_drawn(height):
    drawing, told = in_report(bars())
    assert not [n for n in told if SMALL.search(n)]
    texts = texts_of(drawing.draw(5, height))
    page = drawing.figure._layout_of(5, height)
    shown = sum(t.part == "data_labels" for t in page.texts) - TOTALS
    said = [int(m[1]) for t in texts if (m := SMALL.fullmatch(t))]
    assert said == ([8 - shown] if shown < 8 else [])


def test_at_least_two_sizes_have_another_note():
    """Without this, the test above could not fail."""
    drawing, _ = in_report(bars())
    counts = {
        sum(t.part == "data_labels" for t in drawing.figure._layout_of(5, h).texts)
        for h in (1.6, 2.2, 3.0, 6.0)
    }
    assert len(counts) > 1


def test_every_other_note_stays_on_the_page():
    plot = bars().add_footnote("My own note.")
    drawing, told = in_report(plot)
    whole = plot.layout(height=2.5)._layout_of()
    assert SMALL.search(" ".join(whole.notes))
    want = [n for n in whole.notes if not SMALL.search(n)]
    assert told == [*want, "My own note."]
    drawn = texts_of(drawing.draw(5, 2.5))
    assert not [t for t in drawn for n in told if t == n]


def test_hidden_notes_are_nowhere():
    drawing, told = in_report(bars().add_footnote(visible=False))
    assert told == [] and not SMALL.search(" ".join(texts_of(drawing.draw(5, 1.6))))


def test_a_new_text_for_such_a_note():
    page = in_report(bars())[0].figure._layout_of(5, 2.2)
    (note,) = (n for n in page.notes if SMALL.search(n))
    plot = bars().layout(width=5, height=2.2)
    drawing, _ = in_report(plot.replace_text({note: "Small ones: no number."}))
    assert "Small ones: no number." in texts_of(drawing.draw(5, 2.2))


@pytest.mark.skipif(not shutil.which("pdftotext"), reason="needs pdftotext")
@pytest.mark.parametrize("paper", ["portrait", "landscape"])
def test_a_report_as_pdf(tmp_path, paper):
    file = tmp_path / "report.pdf"
    report = tr.Report(bars()).title("Answers").page(orientation=paper)
    report.save(str(file))
    words = ["pdftotext", "-layout", str(file), "-"]
    text = subprocess.run(words, capture_output=True, text=True, check=True).stdout
    found = SMALL.findall(text)
    # Of 200: 60, 30, 6, 4, 57, 30, 7 and 6. The totals of 50.0 are not among them.
    printed = len(re.findall(r"(?<!\S)(?:30\.0|15\.0|3\.[05]|2\.0|28\.5)(?!\S)", text))
    assert len(found) <= 1
    assert printed == 8 - int(found[0] if found else 0)


# ---- the other notes that depend on the room


def many_bars():
    table = pd.DataFrame([{"term": f"t{i:02}", "arm": arm}
                          for i in range(16) for arm in "ABC"])  # fmt: skip
    return ts.plot.bars(
        table, "term", one_row_per_subject=True, by="arm", horizontal=False
    )


def many_cells():
    found = [(f"r{i}", f"c{j}", i * j * 1.5) for i in range(5) for j in range(16)]
    table = pd.DataFrame(found, columns=[*"rcv"])
    return ts.plot.heatmap(table, "v", rows="r", columns="c")


def close_doses():
    table = pd.DataFrame([{"dose": dose, "value": dose / 9 + i % 4}
                          for dose in (0, 1, 2, 4, 50) for i in range(12)])  # fmt: skip
    return ts.plot.dose_response(table, "value", x="dose")


def thin_bands():
    people = pd.DataFrame({"first": ["A"] * 90 + ["B"] * 3, "last": ["A"] * 93})
    return ts.plot.sankey(people, ["first", "last"], one_row_per_subject=True)


@pytest.mark.parametrize(("make", "sizes"), [
    (many_bars, [(4, 4), (12, 4)]), (many_cells, [(3.5, 4), (12, 4)]),
    (close_doses, [(4, 4), (14, 4)]), (thin_bands, [(5, 2.5), (5, 9)]),
])  # fmt: skip
def test_other_notes_of_this_kind(make, sizes):
    """Each of them is printed in the figure that needs it, and not told to the page."""
    drawing, told = in_report(make())
    pages = [drawing.figure._layout_of(*size) for size in sizes]
    small, large = ({*page.by_size} for page in pages)
    assert small and small != large and not (small | large) & {*told}
    for size, page in zip(sizes, pages, strict=True):
        drawn = " ".join(texts_of(drawing.draw(*size)))
        assert all(n in drawn for n in page.by_size)
        assert all(n not in drawn for n in (small | large) - {*page.by_size})


def test_places_that_no_size_can_show_stay_on_the_page():
    table = pd.DataFrame([{"id": i, "hour": hour, "value": i + hour}
                          for i in range(5) for hour in (0, 1, 24)])  # fmt: skip
    _, told = in_report(ts.plot.means(table, "value", x="hour", id="id"))
    assert "Number of subjects not shown at 1." in told


# ---- combined figures


@pytest.mark.parametrize("letters", [False, True])
@pytest.mark.parametrize("height", [2.2, 3.0, 7.0])
def test_a_combined_figure(letters, height):
    both = ts.plot.combine([bars(), bars().add_footnote("Mine.")], letters=letters)
    said = both.__tabreport__()
    assert not SMALL.search(" ".join(said["add_footnote"]))
    assert any(n.endswith("Mine.") for n in said["add_footnote"])
    texts = texts_of(said["data"].draw(8, height))
    page, placed = said["data"].combined._sheet(8, height)
    shown = [sum(t.part == "data_labels" for t in p.page.texts) - TOTALS
             for p in placed]  # fmt: skip
    counts = [int(m[1]) for t in texts if (m := SMALL.search(t))]
    assert counts == ([8 - shown[0]] if shown[0] < 8 else [])  # both are alike
    assert "Mine." not in " ".join(plain(t.line) for t in page.texts)


def test_hidden_notes_of_a_part_are_not_told():
    quiet = bars().add_footnote("Mine.").add_footnote(visible=False)
    both = ts.plot.combine([bars().add_footnote("Yours."), quiet])
    notes = " ".join(both.__tabreport__()["add_footnote"])
    assert "Yours." in notes and "Mine." not in notes


@pytest.mark.parametrize(("letters", "head"), [
    ("A", "A, B: "), ("a", "a, b: "), (False, "Figure 1, Figure 2: "),
])  # fmt: skip
def test_an_equal_count_of_two_figures_says_that_it_is_of_each(letters, head):
    """4 segments in each are 8 in the picture, so "4 segments" alone is wrong."""
    mine = bars().add_footnote("Mine.")
    both = ts.plot.combine([mine, mine], letters=letters).layout(height=2.5)
    notes = both._sheet()[0].notes
    small = [n for n in notes if SMALL.search(n)]
    assert len(small) == 1 and small[0].startswith(head)
    assert "Mine." in notes  # true for both, and no count
    drawn = both.__tabreport__()["data"].draw(8, 2.5)
    (told,) = (t for t in texts_of(drawn) if SMALL.search(t))
    assert told.startswith(head)


def test_an_equal_count_of_two_of_three_figures_names_them():
    other = bars().data_labels(visible=False)
    both = ts.plot.combine([bars(), other, bars()]).layout(width=10, height=2.5)
    (small,) = (n for n in both._sheet()[0].notes if SMALL.search(n))
    assert small.startswith("Figure 1, Figure 3: ")


@pytest.mark.parametrize(("titles", "head"), [
    (("Study 1", "Study 1"), "Figure 1, Figure 2: "),
    (("Study 1", "Study 2"), "Study 1, Study 2: "),
    (("Study 1", "Study 2", "Study 1"), "Figure 1, Figure 2, Figure 3: "),
])  # fmt: skip
def test_equal_titles_do_not_name_the_figures(titles, head):
    both = ts.plot.combine([[bars().title(t)] for t in titles])
    page = both.layout(width=5, height=2.5 * len(titles))._sheet()[0]
    (small,) = (n for n in page.notes if SMALL.search(n))
    assert small.startswith(head)


def test_a_note_without_a_number_stands_there_once():
    both = ts.plot.combine([many_cells(), many_cells()], letters=True)
    words = "The cells are too small to show their numbers."
    assert words in both.layout(width=7)._sheet()[0].notes
