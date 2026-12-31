"""``.texts(decimal_mark=",")``: our numbers get a comma, texts of the data do not."""

from __future__ import annotations

import io
import re
from typing import Any

import numpy as np
import pandas as pd
import pdfplumber
import pytest
import tabreport as tr

import tabsummary as ts
from tabsummary._great_tables import _level

R = np.random.default_rng(3)
N = 200
DATA = pd.DataFrame(
    {
        "id": range(N),
        "arm": R.choice(["Drug", "Placebo"], N),
        "dose": R.choice([0.1, 0.5], N),
        "x": R.normal(60, 9, N).round(1),
        "age": R.normal(50, 9, N).round(),
        "c": R.choice(["Yes", "No"], N),
        "cream": R.choice(["10.5% cream", "None"], N),
        "time": R.exponential(10, N).round(1),
        "e": R.integers(0, 2, N),
    }
)
MODEL: dict[str, Any] = {
    "kind": "logistic", "event": {"e": 1}, "predictors": ["x", "c"],
}  # fmt: skip
POINT = re.compile(r"\d\.\d")


def comma(table: Any) -> Any:
    return table.texts(decimal_mark=",")


def cells(table: Any) -> list[str]:
    frame = table.frame
    return [str(v) for name in frame.columns[1:] for v in frame[name] if v]


def labels(table: Any) -> list[str]:
    return [*table.frame["label"]]


# ---- all tables of a study


def test_a_study_gives_its_texts_to_a_model() -> None:
    study = ts.subject_data(DATA, id="id", by="arm")
    study = study.texts({"p": "P value", "Mean (SD)": "MW"}, decimal_mark=",")
    made, own = study.model(**MODEL), comma(ts.model(DATA, **MODEL))
    assert cells(made) == cells(own)
    assert "P value" in str(made) and "P value" not in str(own)


def test_a_study_gives_its_abbreviations_to_a_model() -> None:
    study = ts.subject_data(DATA, id="id", by="arm").abbreviations()
    assert study.model(**MODEL).notes[-1].startswith("Abbreviation")


# ---- texts of the data


def test_a_percent_in_a_category_stays() -> None:
    made = comma(ts.summary(DATA, ["cream", "x"], by="arm"))
    assert "10.5% cream" in labels(made)


def test_a_label_in_a_note_stays() -> None:
    data = DATA.assign(c=DATA["c"].where(DATA["id"] > 5))
    names = {"c": "Dose above 0.5 mg"}
    made = comma(ts.summary(data, names, by="arm", missing=False))
    assert any("Dose above 0.5 mg" in note for note in made.notes)
    assert not any("0,5" in note for note in made.notes)


def test_the_limits_of_stars_change_beside_groups_of_the_same_name() -> None:
    table = ts.summary(DATA, ["x"], by="dose").p_values(stars=(0.1, 0.05, 0.01))
    made = comma(table)
    assert "* p < 0,1, ** p < 0,05, *** p < 0,01." in made.notes
    assert any(c.startswith("0.1") for c in made.frame.columns)


LISTED = pd.DataFrame(
    {
        "id": list("AABBCC"),
        "hour": [0.5, 1.5] * 3,
        "value": [1.25, 2.5, 3, 4.75, 1000.5, 6],
        "text": ["<0.5", "2.5", "3", "5 (dil. 1.5)", "BLQ, 0.1", "6"],
        "late": ["Y", "", "", "", "", ""],
    }
)


def test_a_listing_changes_values_and_no_reasons_or_texts() -> None:
    table = ts.listing(
        LISTED, "value", rows="id", columns="hour", text="text",
        marks={"Sample 2.5 h late, 3 times": {"late": "Y"}},
    ).stats(["n", "mean (sd)"])  # fmt: skip
    made = comma(table)
    assert "a = Sample 2.5 h late, 3 times." in made.notes
    assert {"5 (dil. 1.5)", "BLQ, 0.1"} <= {*cells(made)}
    assert any(re.fullmatch(r"\d+,\d+ \(\d+,\d+\)", c) for c in cells(made))
    assert any(note.startswith("BLQ, 0.1 counts as 1000") for note in made.notes)
    values = comma(ts.listing(LISTED, "value", rows="id", columns="hour"))
    assert "1000,50" in cells(values) and "1000.50" not in cells(values)
    assert [c for c in values.frame.columns if "0.5" in c]


def test_a_text_column_of_finished_numbers_stays() -> None:
    data = pd.DataFrame(
        {
            "p": ["a", "b"], "arm": ["x"] * 2, "m": [1234.5, 0.5],
            "lo": [-1.5, 0], "hi": [2.5, 1234.5], "txt": ["v1.2, 2024", "12.05.2024"],
        }
    )  # fmt: skip
    table = ts.from_numbers(data, rows="p", columns="arm")
    made = comma(table.stats(["{m:.1f} ({lo:.1f}, {hi:.1f})", "{txt}"]))
    assert "1234,5 (-1,5; 2,5)" in cells(made)
    assert {"v1.2, 2024", "12.05.2024"} <= {*cells(made)}


def test_a_date_in_words_stays() -> None:
    data = DATA.assign(day=pd.Timestamp("2024-01-05"))
    table = ts.summary(data, ["day"], by="arm").precision(date="%d.%m.%y, %H")
    assert not any("05,01" in c for c in cells(comma(table)))


# ---- numbers that are ours, in labels and notes


def test_the_label_of_percentiles_changes_with_its_numbers() -> None:
    made = comma(ts.summary(DATA, ["x"], by="arm").stats(["p2.5, p97.5", "mean"]))
    assert "P2,5; P97,5" in labels(made)
    assert not [c for c in cells(made) if POINT.search(c)]


def test_the_level_of_an_interval_changes_everywhere() -> None:
    table = ts.summary(DATA, ["x"], by="arm", confidence=0.975).stats("mean (ci)")
    made = comma(table.compare("Placebo", "difference (ci)"))
    texts = [*labels(made), *made.frame.columns, *made.notes]
    assert not [t for t in texts if POINT.search(t)]
    assert "97,5% CI" in str(made).split("───\n")[1]
    assert any("97,5% CI" in t for t in labels(made))
    assert any("97,5% CI" in t for t in made.notes)


def test_times_and_steps_of_a_table_change() -> None:
    table = ts.survival(
        DATA, time="time", event={"e": 1}, by="arm", at=[2.5, 5]
    ).stats(["event-free (ci)", "mean time to 7.5"])
    made = comma(table)
    assert any(text.startswith("At 2,5") for text in labels(made))
    assert any("to 7,5" in text for text in labels(made))
    model = comma(ts.model(DATA, **MODEL, per={"x": 0.5}))
    assert any("per 0,5" in text for text in labels(model))


def test_the_numbers_of_notes_change() -> None:
    fit = comma(ts.model(DATA, **MODEL).show_fit())
    assert any("ROC curve = 0," in note for note in fit.notes)
    cross = comma(ts.crosstab(DATA, rows="c", columns="arm").p_values())
    assert any("p = 0," in note for note in cross.notes)
    margin = ts.summary(DATA, "c", by="arm").compare("Placebo", "difference")
    margin = comma(margin.p_values(not_worse_by=0.15, higher_is_better=True))
    assert any("margin 0,15" in note for note in margin.notes)


def test_a_cell_of_nobody_keeps_its_form() -> None:
    data = pd.DataFrame({"g": ["a", "b"] * 4, "c": ["x", "y"] * 3 + ["x", "x"]})
    table = ts.summary(data, "c", by="g")
    made = comma(table.stats(categories="({percent}% of {N})"))
    assert made.cell("y", "a").replace(" ", "") == "(0%of4)"
    made = comma(table.stats(categories="{n}, {N} ({percent})"))
    assert made.cell("y", "a") == "0; 4"


# ---- in line


def places(table: Any, *numbers: str) -> set[float]:
    """Where the mark of each of these numbers stands, from the left, in points."""
    out = io.BytesIO()
    tr.Report(table).page(font="Courier New").save(out, format="pdf")
    page = pdfplumber.open(out).pages[0]
    found = {}
    for word in page.extract_words():
        if word["text"] in numbers:
            whole = re.split("[.,]", word["text"])[0]
            found[word["text"]] = round(word["x0"] + 5.4 * len(whole), 1)
    assert {*found} == {*numbers}
    return {*found.values()}


def test_three_decimals_line_up_with_whole_numbers() -> None:
    data = pd.DataFrame({"arm": ["a", "b"] * 5, "x": [50, 61, 72, 83, 94] * 2})
    table = ts.summary(data, ["x"], by="arm").stats(["n", "mean", "max"])
    table = table.precision(mean=".3f")
    made = comma(table)
    point, new = str(table), str(made)
    assert re.sub(r"(?<=\d)\.(?=\d)", ",", point) == new
    assert places(made, "72,000") == places(table, "72.000")
    html = table._repr_html_(), made._repr_html_()
    body = [re.findall(r"<span[^>]*>([^<]*)<", one) for one in html]
    assert body[0]
    assert [re.sub(r"(?<=\d)\.(?=\d)", ",", one) for one in body[0]] == body[1]


@pytest.mark.parametrize("more", [[], ["5.2 (10.4)*"]])
def test_the_second_number_lines_up_before_stars_too(more: list[str]) -> None:
    texts = ["1.234 (0.125)**", "12.500 (10)*", "0.750 (3.250)", *more]
    swap = str.maketrans(".,", ",.")
    plain = _level(texts, [""] * len(texts), None)
    made = _level([text.translate(swap) for text in texts], [""] * len(texts), ",")
    assert plain != texts
    assert [text.translate(swap) for text in made] == plain


def test_a_combined_table_of_both_marks_still_prints() -> None:
    first, second = (
        ts.summary(DATA, [n], by="arm").stats("mean (sd)") for n in ("x", "age")
    )
    both = ts.combine({"A": comma(first), "B": second})
    assert "," in both.cell("A > x, mean (SD)", "Drug")
    assert "." in both.cell("B > age, mean (SD)", "Drug")
    assert not [c for c in cells(comma(both)) if POINT.search(c)]
    assert not [c for c in cells(both.texts(decimal_mark=".")) if "," in c]
