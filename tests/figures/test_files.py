"""Files, notebooks and reports."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import pdfplumber
import pytest
import tabreport as tr
from docx import Document
from PIL import Image

import tabsummary as ts
from tabsummary import InputError

PEOPLE = pd.DataFrame(
    {
        "months": [2, 4, 5, 9, 3, 6, 8, 12],
        "died": [1, 1, 0, 1, 1, 0, 1, 0],
        "arm": ["Placebo"] * 4 + ["Drug"] * 4,
    }
)
NOTES = "Source: study A.\nCut-off: 1 March 2024.\nOne subject had no visit."


def plot():
    return (
        ts.plot.survival(PEOPLE, time="months", event={"died": 1}, by="arm")
        .add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")
        .title("Overall survival")
    )


@pytest.mark.parametrize("kind", ["png", "tiff", "pdf", "svg", "html"])
def test_every_kind_of_file(tmp_path, kind):
    plot().layout(width="120 mm").save(path := tmp_path / f"km.{kind}", dpi=150)
    raw = path.read_bytes()
    assert len(raw) > 2000
    if kind in ("png", "tiff"):
        with Image.open(path) as image:
            assert image.width == pytest.approx(120 / 25.4 * 150, abs=1)
            assert image.info["dpi"][0] == pytest.approx(150, abs=1)
            left = np.asarray(image.convert("L"))[:, :4]
        assert left.min() > 200, "something is cut at the left"
    if kind == "pdf":
        with pdfplumber.open(path) as file:
            page = file.pages[0]
            assert page.width == pytest.approx(120 / 25.4 * 72, abs=0.5)
            assert "Overall survival" in page.extract_text()
    if kind in ("svg", "html"):
        assert "Overall survival" in raw.decode() and "/Users/" not in raw.decode()


def test_the_same_figure_gives_the_same_file(tmp_path):
    for kind in ("pdf", "svg", "png"):
        assert plot()._bytes(kind, 100) == plot()._bytes(kind, 100)


def test_the_mouse_shows_values_in_a_web_page(tmp_path):
    plot().save(path := tmp_path / "km.html")
    page = path.read_text(encoding="utf-8")
    assert re.search(r"<title>Drug</title>", page)
    assert 'aria-label="Kaplan-Meier curves' in page


def test_a_notebook_shows_the_picture_with_a_text_for_everybody():
    shown = plot()._repr_html_()
    assert shown.startswith('<img alt="Kaplan-Meier curves') and "base64" in shown
    assert "Kaplan-Meier curves" in repr(plot()) and "inches" in repr(plot())


def test_matplotlib_of_the_user_stays_as_it_is():
    import matplotlib as mpl

    with mpl.rc_context({"lines.linewidth": 30, "font.size": 40, "axes.grid": True}):
        before = dict(mpl.rcParams)
        ours = plot()._bytes("png", 80)
        assert dict(mpl.rcParams) == before
    assert ours == plot()._bytes("png", 80)


def test_a_dollar_is_a_dollar(tmp_path):
    """matplotlib reads what stands between two of them as mathematics."""
    plot().title("From $5 to $10 a day").save(path := tmp_path / "cost.pdf")
    with pdfplumber.open(path) as file:
        assert "From $5 to $10 a day" in file.pages[0].extract_text()


def test_customize_changes_the_finished_picture():
    seen = []

    def change(figure, axes):
        seen.append((figure, axes))
        axes.plot([0, 12], [0, 100], color="red", gid="mine")

    raw = plot().customize(change)._bytes("svg").decode()
    assert 'id="mine"' in raw and len(seen) == 1
    assert plot()._bytes("svg").decode().count("mine") == 0


# ---- in a report


def report():
    return tr.Report(plot().add_footnote(NOTES))


def test_title_and_notes_belong_to_the_report(tmp_path):
    path = tmp_path / "km.pdf"
    report().save(path)
    with pdfplumber.open(path) as file:
        assert len(file.pages) == 1
        said = file.pages[0].extract_text()
        assert not file.pages[0].images  # lines and letters, not a picture
        fonts = {c["fontname"].split("+")[-1] for c in file.pages[0].chars}
    assert said.count("Overall survival") == 1
    for note in NOTES.split("\n"):
        assert said.count(note) == 1
    assert said.index("Number at risk") < said.index("Source: study A.")
    assert any("Courier" in f or "Liberation" in f for f in fonts) and len(fonts) > 1


@pytest.mark.parametrize("wide", [None, 4])
def test_the_figure_gets_the_size_it_asked_for(tmp_path, wide):
    """Three notes below, and the height is still that of the figure."""
    figure = plot().add_footnote(NOTES)
    figure = figure.layout(width=wide or 6, height=3.5)
    path = tmp_path / "km.rtf"
    tr.Report(figure).save(path)
    raw = path.read_text(encoding="ascii")
    goal = [int(v) / 1440 for v in re.findall(r"\\pic(?:w|h)goal(\d+)", raw)]
    assert goal == pytest.approx([wide or 6, 3.5], abs=0.02)
    path = tmp_path / "km.docx"
    tr.Report(figure).save(path)
    (shape,) = Document(str(path)).inline_shapes
    assert (shape.width.inches, shape.height.inches) == pytest.approx(
        (wide or 6, 3.5), abs=0.02
    )


def test_letters_keep_their_size_beside_a_table(tmp_path):
    table = pd.DataFrame({"Group": ["Placebo", "Drug"], "Median": [4, 8]})
    page = tr.one_page([plot(), tr.Report(table)])
    path = tmp_path / "one.pdf"
    page.save(path)
    with pdfplumber.open(path) as file:
        letters = [c for c in file.pages[0].chars if c["upright"]]
    sizes = {round(c["size"], 1) for c in letters if "Courier" not in c["fontname"]}
    usual = plot()._looks().base().size
    assert min(sizes) >= 0.8 * usual and round(usual, 1) in sizes


def test_save_refuses_a_kind_it_does_not_know(tmp_path):
    with pytest.raises(InputError, match=r"must end in \.pdf"):
        plot().save(tmp_path / "km.doc")
