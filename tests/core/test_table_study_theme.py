"""``ts.subject_data(...).theme(ours)``: one look for every table of the study."""

from __future__ import annotations

import warnings
from typing import Any

import pytest
import tabreport as tr
from table_data import EVENTS, SUBJECTS, VISITS, only_page, safety, stops

import tabsummary as ts

OURS = (
    tr.Theme()
    .font("Courier New", fontsize=8)
    .precision(mean=".3f")
    .add_footnote("Source: the trial.")
    .stat_labels(visible=False)
    .page_header(right="Page {page}")
)


def says(given: Any) -> Any:
    return tr.Report(given)._ready()[0].says


def study() -> Any:
    return safety().theme(OURS)


def ages(subjects: Any) -> Any:
    return subjects.table().add_summary("age", stats=["n", "mean"])


def test_every_table_has_it() -> None:
    once, each = ages(study()), ages(safety()).theme(OURS)
    assert str(once) == str(each)
    assert "69.000" in str(once)
    assert "Source: the trial." in str(once)
    assert says(once).page == says(each).page
    events = study().table(EVENTS).add_count("term")
    assert "n (%)" not in str(events)
    assert "Source: the trial." in str(events)


def test_the_study_before_stays_as_it_is() -> None:
    old = safety()
    old.theme(OURS)
    assert "Source" not in str(ages(old))


def test_the_theme_and_the_steps_of_a_table_lie_on_top() -> None:
    table = ages(study()).theme(tr.Theme().precision(mean=".2f"))
    assert "69.00 " in str(table) and "Source: the trial." in str(table)
    shown = study().table().add_count("sex").stat_labels(visible=True)
    assert "n (%)" in str(shown)


@pytest.mark.parametrize("ours", [".3f", ".0f"])
def test_the_decimals_of_a_table_win(ours: str) -> None:
    theme = tr.Theme().precision(mean=ours, sd=ours)
    own = safety().theme(theme).table().add_summary("age", stats="mean (sd)")
    with_step = str(own.precision(mean=".1f"))
    safe = SUBJECTS[(SUBJECTS["arm"] == "Placebo") & (SUBJECTS["safe"] == "Y")]
    sd = safe["age"].std()
    assert f"69.0 ({sd:{ours}})" in with_step
    assert f"69.00 ({sd:.2f})" in str(own.precision(".2f"))
    one = str(own.precision(mean=".1f", rows="age"))
    assert "69.0 (" in one
    said = safety().theme(theme).table().add_summary("age", stats="{mean:.1f}")
    assert "69.0 " in str(said)
    each = safety().table().add_summary("age", stats="mean").precision(mean=".1f")
    assert "69.0 " in str(each.theme(theme)) and "69.0 " in str(theme_on(each, theme))


def theme_on(table: Any, theme: Any) -> Any:
    return tr.Report(table).theme(theme)


def test_a_decimal_comma_of_the_study() -> None:
    table = ages(safety().theme(tr.Theme().formats(decimal_mark=",")))
    assert "69,0" in str(table)


def test_a_report_and_a_list_of_tables_have_it() -> None:
    table = ages(study())
    assert says(tr.Report(table).theme("journal")).page.font == "Times New Roman"
    both = tr.Report({"t_1": table, "t_2": ages(study())})
    notes = [one.says.theme_notes for one in both._ready()]
    assert notes == [("Source: the trial.",)] * 2


def test_blocks_of_one_table_keep_it() -> None:
    own = study()
    blocks = {"Age": ages(own), "Sex": own.table().add_count("sex")}
    table = ts.concat(blocks)
    assert str(table).count("Source: the trial.") == 1


def test_it_has_a_name_too() -> None:
    assert says(ages(safety().theme("journal"))).page.font == "Times New Roman"


def test_it_keeps_the_colors_of_the_treatments() -> None:
    own = safety().plot_theme(colors={"Drug": "red"}).theme(OURS)
    figure = own.plot.boxplot("age")
    looks = figure._looks()
    assert looks.base().names[0] == "Courier New"
    boxes = [m for m in figure._spec.panels[0].marks if m.part == "boxes"]
    (drug,) = [looks.look("boxes", "Drug", own=m.own) for m in boxes
               if m.group == "Drug"]  # fmt: skip
    assert drug["color"] == "red"


# ---- figures


def test_a_figure_in_a_report_has_it() -> None:
    figure = study().plot.boxplot("age")
    assert figure._looks().base().size == 8
    given = says(figure)
    assert given.theme_notes == ("Source: the trial.",)
    assert "right" in given.page_header
    assert given.page.font_size == 8


def test_the_theme_of_a_figure_lies_on_top() -> None:
    figure = study().plot.boxplot("age").theme("journal")
    given = says(figure)
    assert given.page.font == "Times New Roman"
    assert given.theme_notes == ("Source: the trial.",)
    back = safety().theme("journal").plot.boxplot("age").theme("clinical")
    assert says(back).page.font != "Times New Roman"


def test_a_figure_of_a_table_and_figures_together_have_it() -> None:
    table = study().table().add_summary("age", stats="mean")
    table = table.add_comparison("difference (ci)", reference="Placebo")
    assert says(ts.plot.forest(table)).theme_notes == ("Source: the trial.",)
    one = study().plot.boxplot("age")
    assert says(ts.plot.combine([one, one])).theme_notes == ("Source: the trial.",)


# ---- mistakes stop at once


@pytest.mark.parametrize(
    "ours",
    [
        tr.Theme().precision(mean=".2f", geometric_mean=".3g", p25=".1f"),
        tr.Theme().precision(kurtosis=".1f"),
        tr.Theme().precision(mean_ci=".2f", rate=".1f"),
        tr.Theme().cells(when={"p": "<0.05"}, bold=True),
        tr.Theme().cells(when="missing", text="-"),
        tr.Theme().stat_labels({"n (%)": "No. (%)", "Min, Max": "Range"}),
        tr.Theme().stat_labels({"Mean (95% CI)": "Mean and interval"}),
        tr.Theme().replace_text(
            {"Placebo": "PBO", "Drug 5 mg": "5 mg", "Missing": "Unknown"}
        ),
    ],
)
def test_right_names_go_on(ours: Any) -> None:
    assert str(ages(safety().theme(ours)))


@pytest.mark.parametrize(
    ("ours", "words"),
    [
        (tr.Theme().precision(maen=".2f"), ["'maen'", "Did you mean 'mean'"]),
        (tr.Theme().precision(tmax=".2f"), ["'tmax'", "theme"]),
        (tr.Theme().cells(when={"percnt": ">2"}, bold=True), ["mean 'percent'"]),
        (tr.Theme().stat_labels({"maen (sd)": "Average"}), ["'maen'", "'mean'"]),
        (
            tr.Theme().replace_text({"Placbo": "PBO"}),
            ["'Placbo'", "Did you mean 'Placebo'"],
        ),
        (tr.Theme().replace_text({"Drog": "X"}), ["'Drog'", "Did you mean 'Drug'"]),
    ],
)
def test_a_misspelled_name_stops_at_the_study(ours: Any, words: list[str]) -> None:
    with pytest.raises(ts.InputError) as found:
        safety().theme(ours)
    assert all(word in str(found.value) for word in words), str(found.value)


def test_a_treatment_in_other_capitals_gets_a_message_with_both() -> None:
    """Nothing stops: it may be a text of another table of the study."""
    with pytest.warns(ts.SummaryWarning, match="'PLACEBO'.*'Placebo'") as found:
        study = safety().theme(tr.Theme().replace_text({"PLACEBO": "PBO"}))
    assert len(found) == 1
    assert "Placebo" in str(ages(study))


def test_no_message_if_the_theme_has_both_texts() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        both = tr.Theme().replace_text({"PLACEBO": "PBO", "Placebo": "PBO"})
        assert "PBO" in str(ages(safety().theme(both)))


def test_what_is_no_theme_stops() -> None:
    stops(lambda: ages(safety().theme("jornal")), "journal")
    stops(lambda: ages(safety().theme({"font": "Arial"})), "theme")


def test_a_function_of_the_study_is_known() -> None:
    def spread(values: Any) -> float:
        return float(values.max() - values.min())

    own = safety(summary_stats=[spread]).theme(tr.Theme().precision(spread=".3f"))
    assert only_page(own.table().add_summary("age"))


def test_visits_use_it() -> None:
    table = study().table(VISITS, row_groups=["param", "visit"])
    assert "Source: the trial." in str(table.add_summary("value"))


# ---- decimals of a theme, and .numbers


def spread(data: Any = SUBJECTS) -> tuple[float, float]:
    safe = data[(data["arm"] == "Placebo") & (data["safe"] == "Y")]
    return safe["age"].mean(), safe["age"].std()


def test_one_format_for_all_statistics_works_in_a_theme() -> None:
    """``Theme().precision(".3f")`` did nothing, without a word."""
    theme = tr.Theme().precision(".3f")
    mean, sd = spread()
    plain = safety().table().add_summary("age", stats="mean (sd)").add_count("sex")
    ways = [
        safety().theme(theme).table().add_summary("age", stats="mean (sd)")
        .add_count("sex"),
        plain.theme(theme), theme_on(plain, theme), plain.precision(".3f"),
    ]  # fmt: skip
    for one in ways:
        assert f"{mean:.3f} ({sd:.3f})" in str(one)
        assert "2 (50.0)" in str(one)
    assert len({str(tr.Report(one)) for one in ways}) == 1


def test_a_step_of_the_table_wins_over_a_named_statistic_of_the_theme() -> None:
    theme = tr.Theme().precision(mean=".3f").precision(".4f")
    table = safety().theme(theme).table().add_summary("age", stats="mean (sd)")
    mean, sd = spread()
    assert f"{mean:.3f} ({sd:.4f})" in str(table)
    assert f"{mean:.2f} ({sd:.2f})" in str(table.precision(".2f"))


def test_a_function_and_a_format_in_one_theme() -> None:
    theme = tr.Theme().precision(".3f", mean=lambda x: f"<{x:.0f}>")
    table = safety().theme(theme).table().add_summary("age", stats="mean (sd)")
    mean, sd = spread()
    assert f"<{mean:.0f}> ({sd:.3f})" in str(table)


@pytest.mark.parametrize("words", [{"mean": ".3f"}, {"format": ".3f"}])
def test_the_text_of_numbers_is_what_prints(words: dict[str, Any]) -> None:
    """``.numbers["text"]`` had the decimals from before the theme."""
    theme = tr.Theme().precision(**words)
    table = safety().theme(theme).table().add_summary("age", stats="mean")
    for one in (table, safety().table().add_summary("age", stats="mean").theme(theme)):
        assert one.numbers["text"].tolist() == ["69.000", "66.000"]
        assert "69.000" in str(one)
        assert "69.000" in str(one.explain("age", "Placebo"))


def test_a_decimal_that_no_table_has_is_skipped() -> None:
    theme = tr.Theme().precision(".3f", kurtosis=".1f", risk_ratio=".4f")
    table = safety().theme(theme).table().add_count("sex")
    assert "2 (50.0)" in str(table)


# ---- the names of a theme


NAMES = tr.Theme().replace_text({"F": "Women", "Placebo": "PBO"})


@pytest.mark.parametrize("place", ["study", "table"])
def test_explain_knows_the_names_of_a_theme(place: str) -> None:
    """By hand: 2 of 4 women with placebo."""
    table = (
        safety().theme(NAMES).table().add_count("sex")
        if place == "study"
        else safety().table().add_count("sex").theme(NAMES)
    )
    for row, column in (("Women", "PBO"), ("F", "PBO"), ("Women", "Placebo"),
                        ("F", "Placebo")):  # fmt: skip
        assert ": 2 (50.0)" in str(table.explain(row, column))
    rows = table.numbers["row"].tolist()
    assert any("Women" in one for one in rows) and not any("F" in x for x in rows)
    own = table.replace_text({"F": "Female"})
    assert ": 2 (50.0)" in str(own.explain("Female", "PBO"))


def test_the_steps_know_the_names_of_a_theme() -> None:
    table = safety().theme(NAMES).table().add_count("sex")
    for column in ("PBO", "Placebo"):
        assert "here" in str(table.cells(rows="F", columns=column, text="here"))
    wrong = table.cells(rows="Women", columns="Placebo", text="here")
    stops(lambda: str(wrong), "only the new text of 'F'")


def test_the_decimals_of_a_variable_belong_to_the_table() -> None:
    """It asked: did you mean 'range'?"""
    ours = tr.Theme().precision(age=".1f")
    stops(lambda: safety().theme(ours), "'age' is a variable", 'rows="age"')
    stops(lambda: safety().theme(tr.Theme().precision(maen=".1f")), "mean")
