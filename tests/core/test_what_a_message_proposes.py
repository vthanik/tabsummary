"""What a message tells the user to write runs, and is the thing that was meant."""

import numpy as np
import pandas as pd
import pytest

import tabsummary as ts

ADSL = pd.DataFrame({"ID": range(1, 13), "ARM": [*"AAAAABBBBBBB"],
                     "AGE": [30, 41, 52, 63, 74, 35, 46, 57, 68, 79, 44,
                             55]})  # fmt: skip
REC = pd.DataFrame(
    [(1, "Rash", "V1"), (1, "Rash", "V2"), (2, "Itch", "V1"), (3, "Fever", "V1"),
     (6, "Rash", "V1"), (7, "Itch", "V1"), (7, "Itch", "V2"), (8, "Itch", "V1"),
     (9, "Cough", "V2"), (2, "Cough", "V2")], columns=["ID", "PT", "VISIT"],
)  # fmt: skip
STUDY = ts.subject_data(ADSL, id="ID", by="ARM")
TIMES = ADSL.assign(T=ADSL["AGE"] / 3, EV=ADSL["ID"] % 2)
FOREST = pd.DataFrame(
    {"who": ["Men", "Women"], "rate": [0.25, 0.8449], "lo": [0.1, 0.555],
     "hi": [0.45, 1.2949], "p": [0.04, 0.9]}
)  # fmt: skip


def said(call):
    with pytest.raises((ts.InputError, AttributeError)) as stop:
        call()
    return str(stop.value)


def bars(**more):
    return STUDY.plot.bars(REC, "PT", **more)


def forest():
    return ts.plot.forest(
        FOREST, label="who", estimate="rate", conf_low="lo", conf_high="hi", p_value="p"
    )


def test_an_estimate_is_no_percent():
    """0.25 stood there as "0.3%"."""
    text = said(lambda: forest().precision(estimate=".1%"))
    assert "estimate is no percent" in text and "'.1f'" in text


def test_a_p_value_needs_decimals():
    """Every p-value, 0.04 and 0.9, stood there as "<1"."""
    for call in (
        lambda: forest().precision(p=".0f"),
        lambda: STUDY.table()
        .add_summary("AGE")
        .add_comparison("p-value")
        .precision(p=".0f"),
    ):
        assert "p-value needs decimals" in said(call)


def test_a_rule_stands_in_quotes_once():
    text = said(lambda: bars(levels={"PT": ["Rash", "Itch"]}, ascending=True))
    assert 'sort="alphabetical"' in text and '""' not in text


@pytest.mark.parametrize("word", ["BH", "bh", "Benjamini-Hochberg"])
def test_the_name_in_r_of_the_false_discovery_rate(word):
    """It was answered with "by", which is another method."""
    table = STUDY.table().add_summary("AGE")
    text = said(lambda: table.add_comparison("p-value", reference="A", p_adjust=word))
    assert "Did you mean 'fdr'?" in text
    with pytest.raises(ts.InputError, match="'fdr'"):
        ts.stat.p_adjust([0.1], word)


def test_the_function_has_the_name_of_the_word():
    assert ts.stat.p_adjust([0.01, 0.04, 0.03, 0.2], "fdr") == pytest.approx(
        [0.04, 0.16 / 3, 0.16 / 3, 0.2]
    )
    assert "p_adjust" in said(lambda: ts.stat.adjust_p)


def test_no_comparison_is_proposed_where_there_is_none():
    labs = pd.DataFrame({"ID": [1, 1], "P": ["ALT", "BILI"], "V": [1.0, 2.0]})
    text = said(lambda: ts.plot.hys_law(labs, "V", test="P"))
    assert "add_comparison" not in text and "parameter=" in text
    for word in ("compare", "test", "tests"):
        text = said(lambda w=word: ts.plot.histogram(ADSL, "AGE", **{w: "t"}))
        assert "add_comparison" not in text


def test_a_value_too_many_is_named_by_its_kind():
    text = said(lambda: ts.plot.bars(REC, "PT", ADSL))
    assert "this DataFrame" in text and "\n" not in text
    assert "write the name of the parameter in front of 'ARM'" in said(
        lambda: ts.plot.bars(REC, "PT", "ARM")
    )
    text = said(lambda: ts.plot.combine(bars(), bars()))
    assert "combine([" in text and "\n" not in text


@pytest.mark.parametrize("times", [np.arange(5, 20, 5), [*np.arange(5, 20, 5)], (5, 10),
                                   range(5, 20, 5), pd.Series([5, 10])])  # fmt: skip
def test_the_times_of_the_bars_are_any_numbers(times):
    plot = ts.plot.survival(TIMES, time="T", event={"EV": 1}, id="ID", by="ARM")
    want = plot.error_bars(times=[float(t) for t in times])
    assert plot.error_bars(times=times)._bytes("svg") == want._bytes("svg")
    for wrong in ([], [True], ["5"], [-1], 5, "5", [float("nan")]):
        assert "times= is a list" in said(lambda w=wrong: plot.error_bars(times=w))


def test_the_direction_in_a_table():
    text = said(lambda: STUDY.table(REC).add_count("PT", sort="descending"))
    assert "ascending=False" in text and "sort_by=" not in text


def test_a_rule_in_a_list_of_names():
    text = said(lambda: bars(sort_by=["B", "frequency"]))
    assert "sort=\"frequency\", or sort_by=['B']" in text
    for words in ({"sort": "frequency"}, {"sort_by": ["B"]}):
        assert len(bars(**words).numbers)


def test_empty_values_of_a_text_need_another_count():
    data = REC.assign(VAL=["High", "Low"] * 5)
    text = said(lambda: str(STUDY.table(data).add_count("VAL").add_missing()))
    assert "add_summary" not in text


def test_a_step_that_counts_subjects_says_so():
    """Itch in arm B: 2 subjects with 3 records."""
    table = STUDY.table(REC).add_count("PT", id="ID", label="Events")
    assert "Each subject is counted once in each row" in str(table)


def test_the_old_word_for_the_times_in_a_table():
    table = ts.table(TIMES, id="ID", columns="ARM")
    text = said(lambda: table.add_survival("T", event={"EV": 1}, at=[3]))
    assert "times=" in text


def test_bars_are_called_bars_also_with_panels():
    data = REC.merge(ADSL.assign(SEX=["F", "M"] * 6)[["ID", "SEX"]])
    notes = " ".join(bars_of(data).notes)
    assert "bars with at least 2 subjects in any group of any panel" in notes
    assert "rows with" not in notes
    alone = ts.plot.bars(
        data, "PT", id="ID", at_least=2, panels="SEX", denominator="with_record"
    )
    assert "bars with at least 2 subjects in any panel are" in " ".join(alone.notes)


def bars_of(data):
    return STUDY.plot.bars(data, "PT", at_least=2, panels="SEX")


@pytest.mark.parametrize("curve", ["survival", "events"])
def test_the_numbers_have_the_limits_of_the_curve_that_is_drawn(curve):
    plot = ts.plot.survival(TIMES, time="T", event={"EV": 1}, id="ID", by="ARM",
                            curve=curve)  # fmt: skip
    rows = plot.numbers.dropna(subset=["drawn_low", "drawn_high"])
    assert len(rows) and (rows["drawn_low"] <= rows["drawn"]).all()
    assert (rows["drawn"] <= rows["drawn_high"]).all()
    fraction = rows[["survival", "conf_low", "conf_high"]].to_numpy() * 100
    want = fraction if curve == "survival" else 100 - fraction[:, [0, 2, 1]]
    assert np.allclose(rows[["drawn", "drawn_low", "drawn_high"]], want)


def test_the_curve_of_an_event_type_has_its_limits_in_percent():
    data = TIMES.assign(WHY=["Died", "Left", "None"] * 4)
    plot = ts.plot.cumulative_incidence(
        data, time="T", event={"WHY": "Died"}, competing={"WHY": "Left"}, id="ID"
    )
    rows = plot.numbers.dropna(subset=["drawn_low", "drawn_high"])
    want = rows[["incidence", "conf_low", "conf_high"]].to_numpy() * 100
    assert len(rows) and np.allclose(rows[["drawn", "drawn_low", "drawn_high"]], want)
    assert (rows["conf_low"] < rows["conf_high"]).any()


@pytest.mark.parametrize(("call", "want"), [
    (lambda: STUDY.table(REC, sections="VISIT"), 'row_groups="VISIT"'),
    (lambda: STUDY.table(REC, percent_of="row"), 'denominator="row_total"'),
    (lambda: STUDY.table(REC).add_count("PT", percent_of="row"), "denominator="),
    (lambda: STUDY.table(REC).add_count("PT", most=5), "top=5"),
    (lambda: STUDY.table().add_comparison("p-value", to="A"), 'reference="A"'),
    (lambda: STUDY.table().add_comparison("p-value", correct_for="holm"),
     'p_adjust="holm"'),
    (lambda: STUDY.table(missing={"AGE": [999]}), "na_values="),
    (lambda: STUDY.table().section_labels(bold=True), ".row_groups()"),
    (lambda: STUDY.table().texts({"a": "b"}), ".replace_text()"),
    (lambda: STUDY.table().level_labels({"a": "b"}), "levels="),
])  # fmt: skip
def test_a_word_from_elsewhere_leads_to_the_one_here(call, want):
    assert want in said(call)


def test_a_class_is_named_once():
    """It printed twice: as a row group, and as the row above its terms."""
    data = REC.assign(SOC="Skin")
    table = STUDY.table(data, row_groups="SOC")
    for step in (table.add_count, table.add_rate):
        text = said(lambda s=step: s("PT", inside="SOC"))
        assert "row_groups=" in text and "inside=" in text
    assert str(STUDY.table(data).add_count("PT", inside="SOC")).count("Skin") == 1
