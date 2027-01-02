"""``.texts(decimal_mark=",")``: our numbers get a comma, texts of the data do not.

The expected texts are made by hand, or are the table with a point, with every number
changed by a rule of this file.
"""

from __future__ import annotations

import io
import re
import zipfile
from typing import Any

import numpy as np
import pandas as pd
import pytest
import tabreport as tr

import tabsummary as ts
from tabsummary._comma import in_words
from tabsummary._errors import SummaryError

PEOPLE = pd.DataFrame(
    {
        "id": [*range(8)],
        "arm": ["Drug", "Placebo"] * 4,
        "sex": ["F", "F", "M", "M"] * 2,
        "x": [1.0, 2.0, 2.5, 2.0, 3.5, 5.0, 5.0, 7.0],
        "cream": ["10.5% cream", "None"] * 4,
        "day": pd.Timestamp("2024-01-05"),
        "time": [1.5, 2.5, 3.0, 4.0, 5.5, 6.0, 7.5, 8.0],
        "died": ["Y", "Y", "N", "Y", "Y", "N", "N", "Y"],
    }
)
# Drug: 1, 2.5, 3.5, 5: mean 3, SD 1.683. Placebo: 2, 2, 5, 7: mean 4, SD 2.449.
STUDY = ts.subject_data(PEOPLE, id="id", labels={"x": "Weight (kg)"})
POINT = re.compile(r"\d\.\d")


def table(**words: Any) -> ts.Table:
    return STUDY.table(columns="arm", **words)


def comma(made: Any) -> Any:
    return made.formats(decimal_mark=",")


def cells(made: Any) -> list[str]:
    frame = tr.Report(made).frame
    return [str(v).strip("\u00a0 ") for n in frame.columns[1:] for v in frame[n] if v]


def labels(made: Any) -> list[str]:
    frame = tr.Report(made).frame
    return [str(one).strip() for one in frame[frame.columns[0]]]


# ---- the cells


def test_a_mean_and_a_range_have_a_comma() -> None:
    made = comma(table().add_summary("x", stats=["mean (sd)", "min, max"]))
    assert cells(made) == ["3,00 (1,683)", "1,0; 5,0", "4,00 (2,449)", "2,0; 7,0"]


def test_an_interval_gets_a_semicolon() -> None:
    made = table().add_summary("x", stats="mean (95% ci)")
    # 3 -/+ 3.1824 x 1.683 / 2 and 4 -/+ 3.1824 x 2.449 / 2
    assert cells(comma(made)) == ["3,00 (0,32; 5,68)", "4,00 (0,10; 7,90)"]


@pytest.mark.parametrize(
    ("stats", "printed"),
    [
        ("{min}, {max}", "1,0; 5,0"),
        ("{min} to {max}", "1,0 to 5,0"),
        ("{mean:.1f} (v1.2)", "3,0 (v1.2)"),
        ("{mean:.1f}, {sd:.1f} kg", "3,0; 1,7 kg"),
        ("{n}, {N}", "4; 4"),
    ],
)
def test_only_the_numbers_of_a_pattern_change(stats: str, printed: str) -> None:
    assert cells(comma(table().add_summary("x", stats=stats)))[0] == printed


def test_a_percentage_has_a_comma_and_a_count_does_not() -> None:
    made = comma(STUDY.table(columns="sex").add_count("died", stats="n/N (%)"))
    # F: ids 0 1 4 5, and 5 lives. M: 2 3 6 7, and 2 and 6 live.
    assert cells(made) == ["1/4 (25,0)", "3/4 (75,0)", "2/4 (50,0)", "2/4 (50,0)"]


def test_a_p_value_has_a_comma() -> None:
    made = (
        table().add_summary("x", stats="mean").add_comparison("p", reference="Placebo")
    )
    both = [cells(one)[-1] for one in (made, comma(made))]
    assert both[1] == both[0].replace(".", ",") != both[0]
    many = pd.DataFrame(
        {
            "id": range(40),
            "arm": ["A", "B"] * 20,
            "x": np.arange(40) % 4 + np.tile([0, 50], 20),
        }
    )
    sure = ts.table(many, id="id", columns="arm").add_summary("x", stats="mean")
    assert "<0,001" in cells(comma(sure.add_comparison("p", reference="A")))


def test_a_function_of_the_user_gives_its_own_text() -> None:
    own = {"Range": lambda x: f"{x.min():.1f}", "Half": lambda x: x.mean() / 2}
    made = cells(comma(table().add_summary("x", stats=own)))
    assert made[:2] == ["1.0", "1,50"]


def test_numbers_of_somebody_else_change_and_their_texts_do_not() -> None:
    given = pd.DataFrame(
        {
            "p": ["a", "b"], "arm": ["x"] * 2, "m": [1234.5, 0.5],
            "lo": [-1.5, 0.0], "hi": [2.5, 1234.5], "txt": ["v1.2, 2024", "12.05.2024"],
        }
    )  # fmt: skip
    made = ts.table().add_numbers(
        given, rows="p", columns="arm", stats=["{m:.1f} ({lo:.1f}, {hi:.1f})", "{txt}"]
    )
    assert {"1234,5 (-1,5; 2,5)", "v1.2, 2024", "12.05.2024"} <= {*cells(comma(made))}


def test_a_date_stays() -> None:
    made = table().add_summary("day", stats="min, max").precision(".1f")
    assert cells(comma(made)) == cells(made)


# ---- texts of the data, and words of our own


def test_a_percent_in_a_category_stays() -> None:
    made = comma(table().add_count("cream"))
    assert "10.5% cream" in labels(made)
    assert "4 (100)" in cells(made)


def test_the_name_of_percentiles_has_a_comma_too() -> None:
    made = table().add_summary("x", stats=["p2.5, p97.5", "mean"])
    assert "P2.5, P97.5" in labels(made)
    assert "P2,5; P97,5" in labels(comma(made))
    assert not [c for c in cells(comma(made)) if POINT.search(c)]


def test_the_level_of_an_interval_changes_everywhere() -> None:
    made = table().add_summary("x", stats="mean (97.5% ci)")
    made = made.add_comparison("difference (97.5% ci)", reference="Placebo")
    assert "97.5% CI" in str(made)
    printed = str(comma(made))
    assert "97,5% CI" in printed
    assert not POINT.search(printed)


def test_the_times_of_a_survival_table_change() -> None:
    made = table().add_survival(
        time="time",
        time_unit="days",
        event={"died": "Y"},
        times=[2.5],
        stats=["event-free (ci)", "mean time to 7.5"],
    )
    assert [one for one in labels(made) if "2.5" in one]
    assert not [one for one in labels(comma(made)) if POINT.search(one)]
    assert [one for one in labels(comma(made)) if "2,5" in one]
    assert [one for one in labels(comma(made)) if "7,5" in one]


@pytest.mark.parametrize(
    "words", ["difference at 2.5 (ci)", "mean time difference to 7.5 (97.5% ci)"]
)
def test_the_time_of_a_comparison_changes(words: str) -> None:
    made = table().add_survival(
        time="time", time_unit="days", event={"died": "Y"}, times=[2.5], stats="at risk"
    )
    made = made.add_comparison(words, reference="Placebo")
    assert POINT.search("".join(labels(made)))
    assert not POINT.search(str(comma(made)))


def test_a_class_of_the_data_keeps_its_limits() -> None:
    levels = {"x": {"Up to 2.5 kg": "<=2.5", "2.6": ">2.5"}}
    made = comma(table(levels=levels).add_count("x", stats="n (%)"))
    assert [one for one in labels(made) if "2." in one] == ["Up to 2.5 kg", "2.6"]


@pytest.mark.parametrize(
    ("note", "printed"),
    [
        ("(overall p = 0.307).", "(overall p = 0,307)."),
        ("(overall p <0.001).", "(overall p <0,001)."),
        ("1 month = 30.4375 days.", "1 month = 30,4375 days."),
        (
            "Rows with at least 66.6% in any group are shown.",
            "Rows with at least 66,6% in any group are shown.",
        ),
        ("Excluded: 2 subjects with 10.5% cream.",) * 2,
    ],
)
def test_the_notes_of_our_own(note: str, printed: str) -> None:
    assert in_words([])(note) == printed


def test_a_note_changes_its_numbers_and_not_the_data() -> None:
    made = table().add_count("cream").add_footnote("Dose above 0.5 mg.")
    assert "Dose above 0.5 mg." in str(comma(made))
    made = table().add_rate(
        rows="Deaths",
        count="events",
        where={"died": "Y"},
        time="time",
        per="100 years",
        time_unit="days",
    )
    assert "1 year = 365.25 days." in str(made)
    assert "1 year = 365,25 days." in str(comma(made))


# ---- the other steps


def test_a_text_of_the_user_wins_with_both_names() -> None:
    made = table().add_summary("x", stats=["p2.5, p97.5", "mean"])
    for old in ("P2.5, P97.5", "P2,5; P97,5"):
        named = comma(made).replace_text({old: "Range 95.0%"})
        assert "Range 95.0%" in labels(named)
        assert "Range 95.0%" in {*named.numbers["row"]}
        assert "Range 95.0%" in labels(
            comma(made.replace_text({"P2.5, P97.5": "Range 95.0%"}))
        )
        again = comma(made).cells(rows=old, columns="Drug", text="none")
        assert cells(again)[0] == "none"
        text = comma(made).explain(old, "Drug").text
        assert text.startswith("P2,5; P97,5 | Drug: 1,00; 5,00")


def test_the_step_can_stand_anywhere() -> None:
    made = table().add_summary("x", stats="mean")
    first = comma(table()).add_summary("x", stats="mean").precision(mean=".3f")
    assert (
        cells(first) == cells(comma(made.precision(mean=".3f"))) == ["3,000", "4,000"]
    )
    str(made)  # calculated already, with a point
    assert cells(comma(made)) == ["3,00", "4,00"]
    assert cells(comma(made).formats(decimal_mark=".")) == ["3.00", "4.00"]


def test_a_theme_can_say_it() -> None:
    ours = tr.Theme().formats(decimal_mark=",")
    made = table().add_summary("x", stats="mean")
    assert cells(made.theme(ours)) == ["3,00", "4,00"]
    assert cells(made.theme(ours).formats(decimal_mark=".")) == ["3.00", "4.00"]


def test_numbers_say_what_is_printed() -> None:
    made = comma(table().add_summary("x", stats=["p2.5, p97.5", "mean (sd)"]))
    numbers = made.numbers
    found = numbers[(numbers["group"] == "Drug") & (numbers["statistic"] == "mean")]
    assert [*found["text"]] == ["3,00"] and [*found["value"]] == [3.0]
    assert "P2,5; P97,5" in {*numbers["row"]}


# ---- in a report


def test_a_report_of_the_table_takes_the_step_too() -> None:
    made = table().add_summary("x", stats=["p2.5, p97.5", "mean (sd)"])
    made = made.replace_text({"P2.5, P97.5": "Range"}).add_footnote("Dose 0.5 mg.")
    report = tr.Report(made).formats(decimal_mark=",")
    assert str(report) == str(comma(made))
    assert "3,00 (1,683)" in str(report) and "Range" in str(report)
    back = tr.Report(comma(made)).formats(decimal_mark=".")
    assert str(back) == str(made)


def test_a_list_and_a_page_reach_the_table() -> None:
    made = table().add_summary("x", stats="mean (sd)")
    for report in (tr.Report([made, made]), tr.one_page([made, made])):
        printed = str(report.formats(decimal_mark=","))
        assert printed.count("3,00 (1,683)") == 2


def test_excel_gets_numbers() -> None:
    out = io.BytesIO()
    made = comma(table().add_summary("x", stats=["mean", "min, max"]))
    made = made.precision(mean=".3f")
    tr.Report(made).save(out, format="xlsx")
    book = zipfile.ZipFile(out)
    sheet, styles = (
        book.read(f"xl/{one}.xml").decode() for one in ("worksheets/sheet1", "styles")
    )
    # A cell with a text has t="s".
    numbers = re.findall(r'<c r="\w+" s="\d+"><v>([^<]*)</v>', sheet)
    assert numbers == ["3", "4"]
    assert "0.000" in styles


def test_three_decimals_line_up_with_whole_numbers() -> None:
    made = table().add_summary("x", stats=["n", "mean", "max"]).precision(mean=".3f")
    swapped = re.sub(r"(?<=\d)\.(?=\d)", ",", str(made))
    assert str(comma(made)) == swapped


def test_a_forest_plot_has_the_comma_once() -> None:
    made = (
        STUDY.table(columns="arm", subgroups="sex")
        .add_summary("x", stats="mean")
        .add_comparison("difference (95% ci)", reference="Placebo")
    )
    point = ts.plot.forest(made).formats(decimal_mark=",")
    new = ts.plot.forest(comma(made))
    assert new._repr_png_() == point._repr_png_() != ts.plot.forest(made)._repr_png_()
    assert ts.plot.forest(comma(made)).formats(decimal_mark=".")._repr_png_() == (
        ts.plot.forest(made)._repr_png_()
    )


def test_only_two_marks_are_allowed() -> None:
    with pytest.raises(
        (SummaryError, tr.ReportError), match="decimal_mark= must be one of"
    ):
        table().formats(decimal_mark=";")  # type: ignore[arg-type]
