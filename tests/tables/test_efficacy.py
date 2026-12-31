"""What a table of an efficacy endpoint asks for: errors, places, medians, times.

Numbers with "R:" beside them come from the script in the comment, on the data of
``validation/data``.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from reference import ADAS, LUNG, SEX, VISITS, expected, line, same, text

import tabsummary as ts

SEXES: dict[str, Any] = {"by": "sex", "levels": SEX}
ARMS: dict[str, Any] = {"by": "arm", "levels": {"arm": ["Placebo", "Low", "High"]}}


def last(result: Any) -> list[str]:
    """What stands in the last column, without the empty cells."""
    return [row[-1] for row in text(result) if row[-1]]


def labels(result: Any) -> list[str]:
    return [row[0].strip() for row in text(result)]


# ---- standard errors


def test_the_standard_error_of_a_difference() -> None:
    both = ts.summary(LUNG, {"age": "Age", "old": "Old"}, **SEXES)
    table = both.compare("Men", "difference (se)")
    # R: t.test(age ~ sex)$stderr 1.21790; sqrt(sum(p * (1 - p) / n)) 6.63641
    assert last(table) == ["-2.3 (1.22)", "-12.2 (6.64)"]
    assert table._board.columns[-1].label == "Women\nminus Men\n(SE)"
    raw = table.tables["comparisons"]
    assert line(raw, column="age")["std_error"] == pytest.approx(1.21789758593)
    numbers = table.numbers
    assert line(numbers, statistic="se", column="old")["value"] == pytest.approx(
        6.63640671306
    )
    below = both.compare("Men", ["difference (se)", "difference (ci)"], place="below")
    assert labels(below)[-2:] == [
        "Difference from Men (SE)",
        "Difference from Men (95% CI)",
    ]
    whole = both.compare("Men", "difference (se), [ci]", place="below")
    assert labels(whole)[-1] == "Difference from Men (SE, 95% CI)"


def test_the_standard_error_from_a_model_and_its_decimals() -> None:
    change = ts.summary(ADAS, {"change": "Change"}, **ARMS).stats("mean (sd)")
    table = change.compare("Placebo", "difference (se)", adjust=["base"])
    # R: summary(lm(change ~ arm + base)): -0.5441 (0.8347), -1.1268 (0.8576)
    assert text(table)[-1][-2:] == ["-0.5 (0.83)", "-1.1 (0.86)"]
    more = table.precision(se=".4f")
    assert text(more)[-1][-2:] == ["-0.5 (0.8347)", "-1.1 (0.8576)"]
    # The decimals of the measured numbers do not belong to a percent.
    old = ts.summary(LUNG, ["old", "age"], **SEXES).precision(".4f")
    assert last(old.compare("Men", "difference (se)"))[0] == "-12.2 (6.64)"


@pytest.mark.parametrize(
    ("make", "measure"),
    [
        (lambda: ts.summary(LUNG, "old", **SEXES), "odds ratio (se)"),
        (lambda: ts.summary(LUNG, "old", **SEXES), "risk ratio (se)"),
        (
            lambda: ts.summary(LUNG, "age", **SEXES).stats("geometric mean"),
            "mean ratio (se)",
        ),
        (
            lambda: ts.survival(LUNG, time="time", event={"event": 1}, **SEXES),
            "hazard ratio (se)",
        ),
    ],
)
def test_a_ratio_has_no_standard_error_of_its_own(make: Any, measure: str) -> None:
    name = measure.removesuffix(" (se)")
    with pytest.raises(ts.InputError, match=f"write '{name} \\(ci\\)'"):
        make().compare("Men", measure)
    raw = make().compare("Men", f"{name} (ci)").tables["comparisons"]
    assert raw["std_error"].isna().all()
    assert (raw["log_std_error"] > 0).all()


def test_a_method_without_a_standard_error_says_so() -> None:
    age = ts.summary(LUNG, "age", **SEXES).stats("median")
    assert "(NE)" not in text(age.compare("Men", "median difference (se)"))[0][-1]
    with pytest.raises(ts.InputError, match="no standard error"):
        age.compare("Men", "median difference (se)", method="exact")


# ---- adjusted means


def test_adjusted_means_with_the_cell_that_was_asked_for() -> None:
    change = ts.summary(ADAS, {"change": "Change"}, **ARMS).stats("mean (sd)")
    two = ["adjusted mean (ci)", "difference (ci)"]
    table = change.compare("Placebo", two, adjust=["base"])
    # R: predict(lm(change ~ arm + base), interval = "confidence") at the mean of base
    assert text(table)[-1][:4] == [
        "  Adjusted mean (95% CI)",
        "2.6 (1.4, 3.7)",
        "2.0 (0.9, 3.2)",
        "1.4 (0.2, 2.6)",
    ]
    raw = line(
        table.numbers, table="adjusted means", group="High", statistic="mean ci low"
    )
    assert raw["value"] == pytest.approx(0.218461040687)
    narrow = change.compare("Placebo", two, adjust=["base"], confidence=0.9)
    assert "Adjusted mean (90% CI)" in labels(narrow)
    many = change.compare(
        "Placebo",
        ["adjusted mean (se)", "LS mean: adjusted mean; ci", "difference (ci)"],
        adjust=["base"],
        place="below",
    )
    assert labels(many) == [
        "Change, mean (SD)",
        "Adjusted mean (SE)",
        "LS mean",
        "Difference from Placebo (95% CI)",
    ]
    assert text(many)[1][1] == "2.6 (0.59)"
    # Without it the row is the same as before.
    plain = change.compare("Placebo", adjust=["base"])
    assert "Adjusted mean (SE)" in labels(plain)


def test_adjusted_means_need_a_model_a_mean_and_a_comparison() -> None:
    change = ts.summary(ADAS, "change", **ARMS).stats("mean (sd)")
    with pytest.raises(ts.InputError, match="adjust="):
        change.compare("Placebo", ["adjusted mean (se)", "difference (ci)"])
    with pytest.raises(ts.InputError, match="'difference \\(ci\\)'"):
        change.compare("Placebo", "adjusted mean (se)", adjust=["base"])
    with pytest.raises(ts.InputError, match="se and ci"):
        change.compare(
            "Placebo", ["adjusted mean (sd)", "difference (ci)"], adjust=["base"]
        )
    only = ts.summary(ADAS, "change", **ARMS).stats("geometric mean")
    with pytest.raises(ts.InputError, match="shows no mean"):
        only.compare("Placebo", ["adjusted mean", "mean ratio"], adjust=["base"])


# ---- the place of a comparison


def test_two_comparisons_below_stand_in_the_order_they_were_written() -> None:
    change = ts.summary(ADAS, {"change": "Change"}, **ARMS).stats("mean (sd)")
    table = change.compare("Placebo", place="below", adjust=["base"])
    table = table.compare("Placebo", place="below", adjust=["base", "site"])
    assert [x for x in labels(table) if x.startswith("Difference")] == [
        "Difference from Placebo, adjusted for base (95% CI)",
        "Difference from Placebo, adjusted for base and site (95% CI)",
    ]
    old = ts.summary(LUNG, {"old": "Old"}, **SEXES)
    ratios = old.compare("Men", "risk ratio (ci)", place="below").p_values()
    ratios = ratios.compare("Men", "odds ratio (ci)", place="below")
    assert labels(ratios) == [
        "Old, n (%)",
        "Risk ratio to Men, not adjusted (95% CI)",
        "p-value",
        "Odds ratio to Men, not adjusted (95% CI)",
    ]


@pytest.mark.parametrize("adjust", [None, ["base"]])
def test_a_comparison_below_stands_below_every_statistic(adjust: Any) -> None:
    table = ts.summary(ADAS, {"change": "Change", "base": "Base"}, **ARMS)
    table = table.stats(["n", "mean", "sd"])
    table = table.compare("Placebo", place="below", adjust=adjust, of="change")
    own = ["Adjusted mean (SE)"] if adjust else []
    assert labels(table.p_values()) == [
        "Change", "n", "Mean", "SD", *own, "Difference from Placebo (95% CI)",
        "p-value", "Base", "n", "Mean", "SD",
    ]  # fmt: skip
    beside = ts.summary(ADAS, "change", **ARMS).stats(["mean", "sd"])
    beside = beside.compare("Placebo", adjust=["base"])
    assert labels(beside)[1:] == ["Mean", "SD", "Adjusted mean (SE)"]


def test_below_each_column_of_a_visit() -> None:
    table = ts.over_time(
        VISITS, {"base": "Base", "change": "Change"}, time="visit", id="id",
        at=[8, 24], **ARMS,
    )  # fmt: skip
    table = table.stats(["n", "mean"]).compare("Placebo", place="below").p_values()
    one = [
        "n", "Mean", "Difference from Placebo (95% CI)", "p-value",
    ]  # fmt: skip
    visit = ["Base", *one, "Change", *one]
    assert labels(table) == ["8", *visit, "24", *visit]


def test_below_a_share_with_several_cells() -> None:
    cells = ["n (%)", "% (ci)"]
    old = ts.summary(LUNG, {"old": "Old"}, **SEXES).stats(categories=cells)
    assert labels(old.compare("Men", place="below").p_values()) == [
        "Old", "n (%)", "% (95% CI)", "Difference from Men (95% CI)", "p-value",
    ]  # fmt: skip
    beside = old.compare("Men")  # once, not in every row
    assert [bool(row[-1]) for row in text(beside)] == [False, True, False]
    part = ts.summary(LUNG, {"part": "Part"}, **SEXES).stats(categories=cells)
    one = ["n (%)", "% (95% CI)", "Difference from Men (95% CI)"]
    table = part.compare("Men", "difference (ci)", place="below").p_values()
    assert labels(table) == ["Part", "a", *one, "b", *one, "c", *one, "p-value"]


# ---- survival: a difference stands beside its own number


def curves(**options: Any) -> ts.Result:
    return ts.survival(
        LUNG, time={"time": "Time"}, event={"event": 1}, **SEXES, **options
    )


def test_a_difference_at_a_time_stands_in_the_row_of_that_time() -> None:
    table = curves(at=[180, 365]).compare(
        "Men", ["difference at 365 (ci)", "hazard ratio (ci)"], place="beside"
    )
    rows = {row[0].strip(): row[-2:] for row in text(table)}
    # R: 52.65 - 33.85 = 18.8, SE sqrt(4.367^2 + 5.974^2) = 7.40
    assert rows["At 365"] == ["18.8 (4.3, 33.3)", ""]
    assert rows["At 180"] == ["", ""]
    assert rows["Time"][0] == ""
    assert rows["Time"][1].startswith("0.5")
    se = curves(at=[365]).compare("Men", "difference at 365 (se)", place="beside")
    assert text(se)[-1][-1] == "18.8 (7.40)"


def test_a_difference_at_a_time_without_a_row_stands_at_the_heading() -> None:
    table = curves(at=[180]).compare("Men", "difference at 365 (ci)", place="beside")
    rows = {row[0].strip(): row[-1] for row in text(table)}
    assert rows["Event-free, % (95% CI)"] == "18.8 (4.3, 33.3)"
    assert rows["At 180"] == ""


# ---- difference of medians and quartiles


def test_the_difference_of_two_median_times() -> None:
    measures = [
        "median difference (ci)",
        "q1 difference (ci)",
        "median difference (se)",
    ]
    table = curves().compare("Men", measures, place="beside")
    rows = {row[0].strip(): row[-3:] for row in text(table)}
    # R: validation/derive/survival.R, "quantile difference": 156 (41.38 to 270.62),
    # SE 58.48, and 79 (-12.18 to 170.18)
    assert rows["Median (95% CI)"] == ["156 (41, 271)", "", "156 (58.5)"]
    assert rows["Q1, Q3"] == ["", "79 (-12, 170)", ""]
    assert "Difference in medians: Kosorok interval." in table.notes
    raw = line(table.tables["comparisons"].iloc[:1])
    want = expected("survival", "quantile difference 0.5")
    for ours, theirs in {
        "estimate": "difference", "std_error": "se", "conf_low": "low",
        "conf_high": "high",
    }.items():  # fmt: skip
        same(raw[ours], want[theirs], ours)
    below = curves().compare("Men", "median difference (ci)")
    assert labels(below)[-2:] == [
        "Compared with Men", "Median difference (95% CI)",
    ]  # fmt: skip
    more = curves().precision(median=".1f").compare("Men", measures[0])
    assert last(more)[-1] == "156.0 (41.4, 270.6)"


def test_a_difference_of_quartiles_that_are_not_reached() -> None:
    rows = [(t, 1, "a") for t in range(1, 9)]
    rows += [(t, int(t < 6), "b") for t in range(3, 11)]
    data = pd.DataFrame(rows, columns=["months", "event", "arm"])
    table = ts.survival(data, time="months", event={"event": 1}, by="arm")
    found = table.compare("a", "q1 difference (ci)")
    assert last(found)[-1] == "2.0 (NE)"
    said = next(n for n in found.notes if "third quartile" in n)
    assert said.startswith("Difference in first quartiles: the interval is unknown")
    assert "window=" in said
    wide = table.compare("a", "q1 difference (ci)", window=3)
    assert "NE" not in last(wide)[-1]
    none = table.compare("a", "median difference (ci)")
    assert last(none)[-1] == "NE"
    assert any(
        n.startswith("Difference in medians: not reached in one") for n in none.notes
    )
    with pytest.raises(ts.InputError, match="without strata= and adjust="):
        table.compare("a", "median difference (ci)", strata="event")
    with pytest.raises(ts.InputError, match="no p-value of its own"):
        table.compare("a", "median difference (ci){stars}")


# ---- time 0, standard errors of the curve


def test_the_curve_at_time_0() -> None:
    table = curves(at=[0, 180]).stats(["event-free (ci)", "event-free (se)"])
    assert curves(at=[0]).cell("At 0", "Men") == "100.0 (100.0, 100.0)"
    # R: summary(survfit(), times = 180): 0.64917, std.err 0.04081
    rows = text(table)
    assert rows[-3][0].strip() == "Event-free, % (SE)"
    assert rows[-2][1] == "100.0 (0.00)"
    assert rows[-1][1] == "64.9 (4.08)"
    free = table.tables["event-free"]
    assert free[free["time"] == 0]["std_error"].tolist() == [0, 0]


@pytest.mark.parametrize("cell", ["se", "median (se)", "event-free (se); median"])
def test_a_standard_error_belongs_to_the_event_free_rate(cell: str) -> None:
    with pytest.raises(ts.InputError, match=r"event-free \(se\)|two rows"):
        curves(at=[180]).stats([cell])


def test_a_note_about_values_that_are_not_shown_names_the_section() -> None:
    people = LUNG.assign(ph=LUNG["sex"].map({1: "Phase A", 2: "Phase B"}))
    table = ts.summary(
        people, {"part": "Part"}, within="ph", levels={"part": ["a", "b"]}
    )
    lost = [n for n in table._board.notes if n.startswith("Not shown")]
    assert lost == [
        "Not shown (ph = Phase A): 63 subjects with another value of part (c).",
        "Not shown (ph = Phase B): 29 subjects with another value of part (c).",
    ]


# ---- events so far, and the statistics as columns


def test_the_number_of_events_up_to_each_time() -> None:
    table = curves(at=[180, 365, 5000]).stats(["at risk; cumulative events"])
    # R: sum(event[sex == 1 & time <= 180]) 48, sum(time[sex == 1] >= 180) 89
    assert [row[1:] for row in text(table)[1:]] == [
        ["89; 48", "71; 14"],
        ["35; 84", "30; 36"],
        ["0; 111", "0; 53"],
    ]
    assert text(table)[0][0] == "At risk; cumulative events"
    said = "Cumulative events = subjects with the event up to that time."
    assert said in table.notes
    with pytest.raises(ts.InputError, match="need times"):
        curves().stats("cumulative events")
    with pytest.raises(ts.InputError, match="cumulative events"):
        ts.summary(LUNG, "age").stats("cumulative events")


def test_times_in_rows_and_statistics_in_columns() -> None:
    table = curves(at=[180, 365], time_unit="days", across="stats")
    columns = [(c.spanners, c.label) for c in table._board.columns]
    men, women = ("Men\nN = 137",), ("Women\nN = 90",)
    names = ["At risk", "Cumulative events", "Event-free, % (95% CI)"]
    assert columns == [(g, name) for g in (men, women) for name in names]
    assert text(table) == [
        ["Time, days", "", "", "", "", "", ""],
        ["  At 180 days", "89", "48", "64.9 (56.3, 72.3)", "71", "14",
         "84.2 (74.8, 90.4)"],
        ["  At 365 days", "35", "84", "33.9 (25.5, 42.4)", "30", "36",
         "52.6 (40.4, 63.5)"],
    ]  # fmt: skip
    more = table.stats(["event-free", "event-free ci", "event-free (se)"])
    assert [c.label for c in more._board.columns][:3] == [
        "Event-free, %", "95% CI", "Event-free, % (SE)",
    ]  # fmt: skip
    # A comparison is a column too, and stands in the row of its time.
    both = table.compare("Men", ["difference at 365 (ci)", "hazard ratio (ci)"])
    assert [row[-2:] for row in text(both)] == [
        ["", "0.59 (0.43, 0.82)"],
        ["", ""],
        ["18.8 (4.3, 33.3)", ""],
    ]
    assert text(table.p_values())[0][-1] == "0.002"


def test_statistics_in_columns_for_each_block_and_from_subject_data() -> None:
    people = LUNG.assign(id=range(len(LUNG)))
    mine = ts.subject_data(people, id="id", by="sex", levels=SEX)
    table = mine.survival(
        time="time", event={"event": 1}, within="part", at=[365], across="stats"
    )
    assert [row[0].strip() for row in text(table)] == [
        "a", "time", "At 365", "b", "time", "At 365", "c", "time", "At 365",
    ]  # fmt: skip
    assert len(table._board.columns) == 6


def test_what_does_not_fit_statistics_in_columns() -> None:
    with pytest.raises(ts.InputError, match="at=\\[6, 12\\]"):
        curves(across="stats")
    with pytest.raises(ts.InputError, match="across"):
        curves(at=[180], across="levels")
    with pytest.raises(ts.InputError, match=r"median.*table of its own"):
        curves(at=[180], across="stats").stats(["median (ci)", "event-free"])
    with pytest.raises(ts.InputError, match='place="below"'):
        curves(at=[180], across="stats").compare("Men", place="below")


# ---- the p-value belongs to the effect beside it

AGE = ts.summary(LUNG, {"age": "Age"}, **SEXES).stats(["mean (sd)", "median"])
# R: t.test(age ~ sex)$p.value 0.06187, wilcox.test(age ~ sex, exact = FALSE) 0.05492


def test_the_p_value_of_a_median_difference_is_the_rank_test() -> None:
    table = AGE.compare("Men", "median difference (ci)").p_values()
    assert last(table) == ["0.055"]
    assert "p-value: Wilcoxon rank sum test." in table.notes
    found = line(table.tables["tests"])
    assert found["p_value"] == pytest.approx(0.0549162608415)
    # The difference of the means keeps the t test.
    means = AGE.compare("Men", "difference (ci)").p_values()
    assert (last(means), "p-value: Welch t test." in means.notes) == (["0.062"], True)
    exact = AGE.compare("Men", "median difference (ci)", method="exact").p_values()
    assert "exact" in exact.tables["tests"]["method"][0].lower()
    chosen = AGE.compare("Men", "median difference (ci)").p_values("t test")
    assert last(chosen) == ["0.062"]
    starred = AGE.compare("Men", "median difference (ci){stars}")
    starred = starred.p_values(stars=[0.06])
    assert last(starred) == ["-3.0 (-5.0, 0.0)*", "0.055*"][1:]


@pytest.mark.parametrize("measure", [None, ["difference (ci)", "median difference"]])
def test_two_effects_of_one_column_have_two_p_values(measure: Any) -> None:
    beside = AGE.compare("Men", measure).p_values()
    assert [row[-1] for row in text(beside)] == ["", "0.062", "0.055"]
    assert "p-value: Welch t test for Age (means)." in beside.notes
    assert "p-value: Wilcoxon rank sum test for Age (medians)." in beside.notes
    below = AGE.compare("Men", measure, place="below").p_values()
    ci = " (95% CI)" if measure is None else ""
    assert labels(below)[3:] == [
        "Difference from Men (95% CI)", "p-value",
        f"Median difference from Men{ci}", "p-value",
    ]  # fmt: skip
    assert [row[-1] for row in text(below)][4::2] == ["0.062", "0.055"]


def test_a_correction_and_letters_of_means_leave_the_medians_out() -> None:
    change = ts.summary(ADAS, "change", **ARMS).stats(["mean (sd)", "median"])
    table = change.compare("Placebo").p_values(correct_for="dunnett")
    assert len(table.tables["tests"]) == 2
    holm = change.compare("Placebo").p_values(correct_for="holm", family="groups")
    p = holm.tables["tests"]
    assert len(p) == 4
    # Holm: twice the smaller p-value, in the two t tests and in the two rank tests
    for _, two in p.groupby("method"):
        assert two["p_corrected"].min() == pytest.approx(2 * two["p_value"].min())
    letters = change.compare("Placebo").p_values(letters="tukey")
    assert "Letters" in " ".join(letters.notes)


# ---- the test statistic


def test_the_statistic_stands_beside_the_p_value() -> None:
    both = ts.summary(LUNG, {"age": "Age", "old": "Old"}, **SEXES).stats("mean (sd)")
    table = both.p_values(statistic=True)
    # R: t.test(age ~ sex)$statistic 1.88 (2.2872 / 1.21790), chisq.test() 3.3009
    assert [row[-2:] for row in text(table)] == [["1.88", "0.062"], ["3.30", "0.069"]]
    assert [c.label for c in table._board.columns[-2:]] == ["Statistic", "p"]
    more = table.precision(statistic=".3f")
    assert [row[-2] for row in text(more)] == ["1.878", "3.301"]
    assert line(table.numbers, statistic="statistic", column="old")[
        "value"
    ] == pytest.approx(3.300939307)
    mixed = both.p_values({"old": "fisher"}, statistic=True)
    assert [row[-2] for row in text(mixed)] == ["1.88", ""]  # Fisher has none
    with pytest.raises(ts.InputError, match="no test statistic"):
        ts.summary(LUNG, "old", **SEXES).p_values("fisher", statistic=True)
    with pytest.raises(ts.InputError, match="statistic= is True or False"):
        both.p_values(statistic="t")


def test_the_statistic_of_each_comparison() -> None:
    change = ts.summary(ADAS, "change", **ARMS).stats("mean (sd)")
    table = change.compare("Placebo", adjust=["base"]).p_values(statistic=True)
    # R: summary(lm(change ~ arm + base)): t -0.652 and -1.314
    keys = [c.label for c in table._board.columns]
    assert keys[3:] == [keys[3], "Statistic", "p", keys[6], "Statistic", "p"]
    row = text(table)[-1]
    assert (row[5], row[8]) == ("-0.65", "-1.31")
    below = change.compare("Placebo", place="below").p_values(statistic=True)
    assert labels(below)[-2:] == ["Statistic", "p-value"]
    curve = curves().compare("Men").p_values(statistic=True)
    # R: survdiff(Surv(time, event) ~ sex)$chisq 10.008
    assert text(curve)[-2] == ["  Statistic", "", "10.01"]


# ---- a p-value in a row of its own


def test_the_p_value_of_a_table_in_a_row_of_its_own() -> None:
    table = ts.summary(LUNG, {"age": "Age", "part": "Part"}, **SEXES)
    table = table.stats(["mean", "sd"]).p_values(place="below")
    assert text(table) == [
        ["Age", "", ""], ["  Mean", "63.4", "61.1"], ["  SD", "9.17", "8.85"],
        ["  p-value", "", "0.062"],
        ["Part, n (%)", "", ""], ["  a", "25 (18.2)", "24 (26.7)"],
        ["  b", "49 (35.8)", "37 (41.1)"], ["  c", "63 (46.0)", "29 (32.2)"],
        ["  p-value", "", "0.094"],
    ]  # fmt: skip
    three = ts.summary(ADAS, {"change": "Change"}, **ARMS).stats("mean (sd)")
    three = three.p_values(place="below", statistic=True)
    assert labels(three)[1:] == ["Statistic, all groups", "p-value, all groups"]
    curve = curves(at=[180]).p_values(place="below")
    assert text(curve)[-1] == ["p-value", "", "0.002"]
    mixed = AGE.compare("Men", "difference (ci)").p_values(place="below")
    assert text(mixed)[-1] == ["  p-value", "", "0.062", ""]


def test_a_p_value_below_in_a_table_over_time() -> None:
    table = ts.over_time(
        VISITS, {"base": "Base", "change": "Change"}, time="visit", id="id",
        at=[8], **ARMS,
    ).stats(["n", "mean"])  # fmt: skip
    table = table.p_values(place="below")
    own = ["n", "Mean", "p-value, all groups"]
    assert labels(table) == ["8", "Base", *own, "Change", *own]


def test_where_a_p_value_cannot_stand() -> None:
    wide = ts.summary(LUNG, "age", across="stats", **SEXES)
    with pytest.raises(ts.InputError, match="one column for each group"):
        wide.p_values(place="below")
    with pytest.raises(ts.InputError, match="'beside', 'below'"):
        AGE.p_values(place="under")
    with pytest.raises(ts.InputError, match="stands below"):
        AGE.compare("Men", place="below").p_values(place="beside")


# ---- the ranks of ordered categories


def test_the_wilcoxon_test_of_ordered_categories() -> None:
    order = {"ecog": [0, 1, 2, 3], **SEX}
    people = LUNG.assign(ecog=LUNG["ecog"])
    ecog = ts.summary(people, "ecog", by="sex", levels=order)
    table = ecog.p_values("wilcoxon")
    # R: wilcox.test(ecog ~ sex, exact = FALSE)$p.value 0.7804
    found = line(table.tables["tests"])
    assert found["p_value"] == pytest.approx(0.780425103865)
    assert "p-value: Wilcoxon rank sum test." in table.notes
    size = pd.cut(ADAS["change"], [-100, 0, 5, 100], labels=["worse", "same", "up"])
    many = ts.summary(
        ADAS.assign(size=size.astype(str)), "size", by="arm",
        levels={"size": ["worse", "same", "up"], **ARMS["levels"]},
    )  # fmt: skip
    # R: kruskal.test(as.integer(size), arm): 2.18312854, p 0.335690971
    three = line(many.p_values("wilcoxon").tables["tests"])
    assert three["statistic"] == pytest.approx(2.18312854)
    assert three["p_value"] == pytest.approx(0.335690971)
    pairs = many.compare("Placebo", "difference (ci)").p_values({"size": "wilcoxon"})
    assert len(pairs.tables["tests"]) == 2
    # In strata: the van Elteren test, as for the same scores as numbers
    numbers = ts.summary(people.assign(score=people["ecog"] + 0.5), "score", **SEXES)
    one = numbers.p_values("wilcoxon", strata="old").tables["tests"]
    two = ecog.p_values("wilcoxon", strata="old").tables["tests"]
    assert two["p_value"][0] == pytest.approx(one["p_value"][0])


def test_the_rank_test_needs_an_order() -> None:
    part = ts.summary(LUNG, {"part": "Part", "old": "Old"}, **SEXES)
    with pytest.raises(ts.InputError, match=r'levels=\{"part": \['):
        part.p_values("wilcoxon")
    with pytest.raises(ts.InputError, match="yes or no"):
        part.p_values({"old": "wilcoxon"})
    with pytest.raises(ts.InputError, match="does not fit"):
        ts.summary(LUNG, "old", **SEXES).p_values("wilcoxon")
    # With numbers in the table the word means the numbers, as before.
    mixed = ts.summary(LUNG, ["age", "part"], **SEXES).p_values("wilcoxon")
    assert [m.split()[0] for m in mixed.tables["tests"]["method"]] == [
        "Wilcoxon", "Chi-square",
    ]  # fmt: skip
