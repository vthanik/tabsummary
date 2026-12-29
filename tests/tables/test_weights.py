"""Tables of surveys. Values: validation/expected/survey.csv, from R survey."""

from __future__ import annotations

import csv
from collections import defaultdict
from functools import partial
from pathlib import Path
from typing import Any

import pandas as pd
import polars as pl
import pytest

import tabular_summary as ts
from tabular_summary._errors import InputError

ROOT = Path(__file__).parents[2] / "validation"


def _expected() -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = defaultdict(dict)
    with (ROOT / "expected/survey.csv").open() as f:
        for r in csv.DictReader(f):
            out[r["test"]][r["element"]] = float(r["value"])
    return out


EXPECTED = _expected()
near = partial(pytest.approx, rel=1e-7)


def schools(**more: Any) -> pd.DataFrame:
    return pd.read_csv(ROOT / "data/survey_apistrat.csv").assign(**more)


def people() -> pd.DataFrame:
    return pd.read_csv(ROOT / "data/survey_nhanes.csv")


def table(columns: Any = ("api00", "sch_wide"), **more: Any) -> Any:
    words = {"by": "awards", "weights": "pw", "strata": "stype"} | more
    return ts.summary(schools(), list(columns), **words)


def nhanes(**more: Any) -> Any:
    words = {"by": "race", "levels": {"race": [2, 1]}} | more
    return ts.summary(
        people(), flags={"High cholesterol": {"high_chol": 1}},
        weights="wt", strata="stratum", clusters="psu", **words,
    )  # fmt: skip


def number(result: Any, statistic: str, group: str = "", **where: Any) -> float:
    """One number behind the table."""
    d = pd.DataFrame(result.numbers)
    for name, value in {"statistic": statistic, **where}.items():
        d = d[d[name] == value]
    d = d[d["group"] == group] if group else d
    assert len(d) == 1, d
    return float(d["value"].iloc[0])


def heads(result: Any) -> list[Any]:
    return [c.count for c in result._board.columns if c.role == "group"]


# ---- cells


def test_the_table_that_prints() -> None:
    out = table()
    assert heads(out) == [2236, 3958]
    assert out.cell("Mean (SD)", "Yes") == "678.4 (119.62)"
    assert out.cell("Yes", "No") == "1171 (52.3)"
    assert out.cell("Yes", "Yes") == "3958 (100)"
    assert out.cell("No", "Yes") == "0"
    assert out.notes[0] == "Weighted analysis. Unweighted N = 200 (No: 87, Yes: 113)."


def test_numbers_against_r() -> None:
    words = ["mean (ci)", "sd", "se", "median (ci)", "q1", "q3", "n", "sum", "min"]
    out = table(["api00"]).stats(words)
    r = EXPECTED["numbers apistrat Yes"]
    get = partial(number, out, group="Yes")
    assert get("mean") == near(r["mean"])
    assert get("mean ci low") == near(r["low 0.95"])
    assert get("mean ci high") == near(r["high 0.95"])
    assert get("sd") == near(r["sd"])
    assert get("se") == near(r["se"])
    assert get("sum") == near(r["total"])
    assert get("median") == near(r["interpolated 0.5 value"])
    assert get("median ci low") == near(r["interpolated 0.5 low 0.95"])
    assert get("median ci high") == near(r["interpolated 0.5 high 0.95"])
    assert get("q1") == near(r["interpolated 0.25 value"])
    assert get("q3") == near(r["interpolated 0.75 value"])
    assert get("n") == near(EXPECTED["table awards Yes"]["N"])
    d = schools()
    assert get("min") == d.loc[d["awards"] == "Yes", "api00"].min()
    notes = " ".join(out.notes)
    assert "95% CI for means: t interval with the survey design." in notes
    assert "95% CI for medians: Woodruff interval with the survey design." in notes


def test_words_made_of_others() -> None:
    out = table(["api00"]).stats(["variance", "cv", "iqr", "range", "p25", "missing"])
    r = EXPECTED["numbers apistrat Yes"]
    get = partial(number, out, group="Yes")
    assert get("variance") == near(r["sd"] ** 2)
    assert get("cv") == near(100 * r["sd"] / r["mean"])
    gap = r["interpolated 0.75 value"] - r["interpolated 0.25 value"]
    assert get("iqr") == near(gap)
    assert get("p25") == near(r["interpolated 0.25 value"])
    assert get("missing") == 0


def test_percents_against_r() -> None:
    out = table(["sch_wide"]).stats(categories=["n/N (%)", "ci", "n_unweighted"])
    get = partial(number, out, group="No", level="Yes")
    r = EXPECTED["table awards No"]
    assert get("n") == near(r["n wide"])
    assert get("N") == near(r["N"])
    assert get("percent") == near(r["percent"])
    assert get("percent ci low") == near(r["low"])
    assert get("percent ci high") == near(r["high"])
    d = schools()
    assert (
        get("n unweighted") == ((d["awards"] == "No") & (d["sch_wide"] == "Yes")).sum()
    )
    both = out.stats(categories="n_unweighted/N_unweighted")
    assert both.cell("Yes", "No") == "39/87"
    assert "95% CI for percentages: Wald interval with the survey design." in out.notes


def test_missing_values_clusters_and_strata() -> None:
    out = nhanes().stats(categories="n (%, ci)")
    get = partial(number, out, group="2")
    r = EXPECTED["table race 2"]
    assert heads(out)[0] == round(r["N"])
    assert get("n") == near(r["n high"])
    assert get("percent") == near(r["percent"])
    assert get("percent ci low") == near(r["low"])
    assert get("percent ci high") == near(r["high"])


def test_the_line_of_missing_values() -> None:
    d = schools()
    d.loc[d["api00"] > 800, "sch_wide"] = None
    out = ts.summary(d, ["sch_wide"], by="awards", weights="pw", strata="stype")
    gone = d[d["sch_wide"].isna() & (d["awards"] == "Yes")]["pw"].sum()
    assert out.cell("Missing", "Yes") == str(round(gone))
    whole = out.stats(categories="n/N (%)")
    full = d[(d["awards"] == "Yes")]["pw"].sum()
    assert number(whole, "N", "Yes", level="Yes") == near(full - gone)
    everybody = ts.summary(
        d, ["sch_wide"], by="awards", weights="pw", strata="stype", percent_of="group"
    ).stats(categories="n/N (%)")
    assert number(everybody, "N", "Yes", level="Yes") == near(full)


@pytest.mark.parametrize("percent_of", ["known", "group"])
def test_rows_without_a_value_and_the_error(percent_of: str) -> None:
    """They are not in the design, but with "group" they are part of the 100%."""
    d = schools()
    d["sch_wide"] = d["sch_wide"].where(d["api00"] <= 700)
    out = ts.summary(
        d, ["sch_wide"], by="awards", weights="pw", strata="stype",
        percent_of=percent_of,
    ).stats(categories="% (ci)")  # fmt: skip
    r = EXPECTED[f"table missing {percent_of}"]
    get = partial(number, out, group="No", level="Yes")
    assert get("percent") == near(r["percent"])
    assert get("percent ci low") == near(r["low"])
    assert get("percent ci high") == near(r["high"])


def test_percent_of_the_line() -> None:
    out = table(["sch_wide"], percent_of="row").stats(categories="n/N (%)")
    no, yes = (EXPECTED[f"table awards {g}"]["n wide"] for g in ("No", "Yes"))
    assert number(out, "percent", "No", level="Yes") == near(100 * no / (no + yes))
    with pytest.raises(InputError, match="percent_of"):
        out.compare("No")


def test_groups_and_blocks_are_subgroups_of_the_design() -> None:
    """The rows that where= takes away still count for the error."""
    whole = table(["api00"]).stats("se")
    cut = table(["api00"], by=None, where={"awards": "Yes"}).stats("se")
    block = table(["api00"], by=None, within="awards").stats("se")
    right = EXPECTED["numbers apistrat Yes"]["se"]
    assert number(whole, "se", "Yes") == near(right)
    assert number(cut, "se") == near(right)
    assert number(block, "se", within="awards = Yes") == near(right)
    assert heads(cut) == [3958]


def test_total_and_joined_groups() -> None:
    out = table(["api00"], by="stype", pool={"H or M": ["H", "M"]}, total=True)
    d = schools()
    size = d.groupby("stype")["pw"].sum()
    assert heads(out) == [round(v) for v in (*size, size["H"] + size["M"], size.sum())]
    all_of = out.stats(["mean", "se"])
    r = EXPECTED["numbers apistrat"]
    assert number(all_of, "mean", "Total") == near(r["mean"])
    assert number(all_of, "se", "Total") == near(r["se"])


def test_subject_data_says_it_once() -> None:
    subjects = ts.subject_data(
        schools().reset_index(names="id"), id="id", by="awards", weights="pw",
        strata="stype",
    )  # fmt: skip
    one, other = subjects.summary(["api00", "sch_wide"]), table()
    assert one.frame.equals(other.frame)
    assert one.notes == other.notes


def test_polars_gives_the_same() -> None:
    out = ts.summary(
        pl.DataFrame(schools()), ["api00", "sch_wide"], by="awards", weights="pw",
        strata="stype",
    )  # fmt: skip
    assert out.frame.to_dict(as_series=False) == table().frame.to_dict("list")


def test_equal_weights_give_the_usual_numbers() -> None:
    d = schools(one=1)
    out = ts.summary(d, ["api00", "sch_wide"], by="awards", weights="one")
    usual = ts.summary(d, ["api00", "sch_wide"], by="awards")
    words = {"rows": ["n", "mean (sd)", "min, max"], "categories": "n/N (%)"}
    assert out.stats(**words).frame.equals(usual.stats(**words).frame)


def test_all_columns_without_the_design() -> None:
    d = schools()[["stype", "pw", "api00", "awards", "dnum"]]
    out = ts.summary(d, by="awards", weights="pw", clusters="dnum")
    labels = [r.label for r in out._board.rows if r.indent == 0]
    assert not [x for x in labels if x.startswith(("pw", "dnum"))]
    assert [x for x in labels if x.startswith("stype")]


def test_rows_without_a_weight_are_left_out() -> None:
    d = schools()
    d.loc[[0, 1], "pw"] = [float("nan"), 0.0]
    out = ts.summary(d, ["api00"], by="awards", weights="pw", strata="stype")
    assert "Excluded: 2 rows with a missing or zero weight." in out.notes
    assert any("Unweighted N = 198" in n for n in out.notes)


def test_answers_as_columns() -> None:
    out = table(["sch_wide"], across="levels")
    assert out.cell("sch_wide", "No | Yes") == "1171 (52.3)"
    stats = table(["api00"], across="stats").stats("mean (sd)")
    assert stats.cell("api00", "Yes | Mean (SD)") == "678.4 (119.62)"
    assert stats._board.columns[-1].spanners == ("Yes\nN = 3958",)


# ---- comparisons


def test_differences_against_r() -> None:
    out = table().compare("No").p_values()
    r = EXPECTED["two groups apistrat"]
    rows = pd.DataFrame(out.tables["comparisons"])
    mean = rows[rows["column"] == "api00"].iloc[0]
    assert mean["estimate"] == near(r["difference"])
    assert mean["std_error"] == near(r["se"])
    assert mean["conf_low"] == near(r["low 0.95"])
    assert mean["conf_high"] == near(r["high 0.95"])
    share = rows[(rows["column"] == "sch_wide") & (rows["level"] == "Yes")].iloc[0]
    assert share["estimate"] == near(100 * r["share difference"])
    assert share["std_error"] == near(100 * r["share difference se"])
    tests = pd.DataFrame(out.tables["tests"]).set_index("column")
    assert tests.loc["api00", "p_value"] == near(r["p"])
    assert tests.loc["sch_wide", "statistic"] == near(
        EXPECTED["chi apistrat wide"]["F"]
    )
    notes = " ".join(out.notes)
    assert "Difference in means: design-based t interval." in notes
    assert "Rao-Scott chi-square test" in notes


def test_difference_of_a_flag_with_missing_values() -> None:
    out = nhanes().compare("1", "difference (ci)", confidence=0.95)
    r = EXPECTED["table race 2"]
    row = pd.DataFrame(out.tables["comparisons"]).iloc[0]
    assert row["estimate"] == near(r["difference"])
    assert row["conf_low"] == near(r["difference low"])
    assert row["conf_high"] == near(r["difference high"])


def test_p_values_against_r() -> None:
    r = EXPECTED["two groups apistrat"]

    def test_of(**words: Any) -> Any:
        by, tests = words.pop("by"), words.pop("tests", None)
        out = table(["api00"], by=by).stats(words.pop("stats", "mean"))
        return pd.DataFrame(out.p_values(tests).tables["tests"]).iloc[0]

    assert test_of(by="stype")["statistic"] == near(r["anova F"])
    assert test_of(by="stype", tests="wilcoxon")["statistic"] == near(r["kruskal F"])
    # R subtracts in the other direction; a test has no direction.
    ranks = test_of(by="awards", stats="median")
    assert abs(ranks["statistic"]) == near(r["rank t"])
    assert ranks["method"] == "Design-based Wilcoxon test"


@pytest.mark.parametrize("order", ["first", "second"])
def test_rao_scott(order: str) -> None:
    d = people()
    out = ts.summary(
        d.assign(high=d["high_chol"].map({0: "No", 1: "Yes"})), ["high"], by="race",
        weights="wt", strata="stratum", clusters="psu",
    )  # fmt: skip
    out = out.p_values(method=None if order == "first" else "second order")
    row = pd.DataFrame(out.tables["tests"]).iloc[0]
    r = EXPECTED["chi nhanes"]
    if order == "first":
        assert row["statistic"] == near(r["F"])
        assert row["p_value"] == near(r["p"])
    else:
        assert row["statistic"] == near(r["second F"])
        assert row["p_value"] == near(r["second p"])


def test_a_level_that_is_not_shown_stays_in_the_design() -> None:
    """Two of the three school types: a subgroup, not another sample."""
    d = schools()
    words: dict[str, Any] = {"by": "awards", "weights": "pw", "strata": "sch_wide"}
    out = ts.summary(d, ["stype"], levels={"stype": ["E", "H"]}, **words).p_values()
    design = ts.stat.survey_design(d["pw"], strata=d["sch_wide"])
    right = ts.stat.survey_chi_square(
        d["awards"], d["stype"], design, where=d["stype"] != "M"
    )
    row = pd.DataFrame(out.tables["tests"]).iloc[0]
    assert row["statistic"] == near(right.statistic)


# ---- what does not work stops


def test_words_that_do_not_work_say_what_does() -> None:
    out = table()
    for step, message in {
        "strata": r"\.compare\(\): strata= .* weights",
        "adjust": r"\.compare\(\): adjust= .* weights",
        "weights": r"\.compare\(\): weights= .* weights",
    }.items():
        with pytest.raises(InputError, match=message):
            out.compare("No", **{step: "stype"}).cell("Yes", "No")
    with pytest.raises(InputError, match=r"\.p_values\(\): strata="):
        out.p_values(strata="stype").cell("Yes", "No")
    with pytest.raises(InputError, match=r"'risk ratio' .* 'difference \(ci\)'"):
        out.compare("No", "risk ratio (ci)").cell("Yes", "No")
    with pytest.raises(InputError, match=r"'fisher' .* 'chi-square'"):
        out.p_values("fisher").cell("Yes", "No")
    medians = table(["api00"]).stats("median")
    with pytest.raises(InputError, match=r"median difference.*Show the mean"):
        medians.compare("No", "median difference (ci)")
    with pytest.raises(InputError, match="With weights show means or percents"):
        medians.compare("No")
    with pytest.raises(InputError, match=r"\.subgroups\(\)"):
        out.compare("No").subgroups("stype").cell("Yes", "No")
    with pytest.raises(InputError, match="tukey"):
        table(["api00"], by="stype").compare("all pairs").p_values(
            correct_for="tukey"
        ).cell("Mean (SD)", "E")
    with pytest.raises(InputError, match="own function does not know"):
        out.p_values(lambda values: 0.5).cell("Yes", "No")


def test_statistics_that_do_not_work() -> None:
    for word in ("geometric mean", "mode", "mad"):
        with pytest.raises(InputError, match="weights"):
            table(["api00"]).stats(word).cell("api00", "No")
    with pytest.raises(InputError, match="weights"):
        table(["api00"]).stats(lambda x: x.mean()).cell("api00", "No")
    for word, column in (("n_unweighted", "api00"), ("n_unweighted (%)", "sch_wide")):
        usual = ts.summary(schools(), [column], by="awards")
        said = {"rows": word} if column == "api00" else {"categories": word}
        with pytest.raises(InputError, match=r"n_unweighted .* weights="):
            usual.stats(**said).cell("Yes", "No")


def test_other_questions_say_what_works() -> None:
    d = schools().reset_index(names="id")
    subjects = ts.subject_data(d, id="id", by="awards", weights="pw", strata="stype")
    works = r"weights.*\.summary\(\)"
    with pytest.raises(InputError, match=works):
        subjects.counts(d[["id", "stype"]], "stype")
    with pytest.raises(InputError, match=works):
        subjects.crosstab(rows="stype", columns="sch_wide")
    with pytest.raises(InputError, match=works):
        subjects.model(kind="linear", value="api00", predictors=["meals"])
    with pytest.raises(InputError, match=works):
        subjects.plot.waterfall("api00")
    with pytest.raises(InputError, match="one table"):
        subjects.summary(d[["id", "api99"]], "api99")
    with pytest.raises(InputError, match="one table"):
        ts.summary(d, ["api00"], id="id", out_of=d, by="awards", weights="pw")
    with pytest.raises(InputError, match="one row for each subject"):
        ts.summary(d.assign(id=1), ["api00"], id="id", weights="pw")


def test_wrong_design() -> None:
    d = schools()
    with pytest.raises(InputError, match="weights="):
        ts.summary(d, ["api00"], strata="stype")
    with pytest.raises(InputError, match=r"weights=.*pww"):
        ts.summary(d, ["api00"], weights="pww")
    with pytest.raises(InputError, match="0 or more"):
        ts.summary(d.assign(pw=-1), ["api00"], weights="pw")
    with pytest.raises(InputError, match="has only one cluster"):
        single = d.assign(stype=["alone", *d["stype"][1:]])
        ts.summary(single, ["api00"], weights="pw", strata="stype").stats("se").cell(
            "api00, SE"
        )


def test_a_lone_cluster_does_not_stop_a_table_without_errors() -> None:
    d = schools()
    single = d.assign(stype=["alone", *d["stype"][1:]])
    out = ts.summary(single, ["api00", "sch_wide"], weights="pw", strata="stype")
    assert out.cell("Mean (SD)") == table(by=None).cell("Mean (SD)")


def test_stars_follow_the_test_with_weights() -> None:
    out = table(["api00"], by="stype").stats("mean").p_values(stars=True)
    p = pd.DataFrame(out.tables["tests"]).iloc[0]["p_value"]
    assert 0.03 < p < 0.04
    assert out.frame["p"].iloc[0] == "0.034*"
    with pytest.raises(InputError, match="letters= does not work with weights"):
        table(["api00"], by="stype").stats("mean").p_values(letters="tukey")


def test_the_statistic_and_the_place_of_a_p_value() -> None:
    beside = table().p_values(statistic=True)
    top = beside.frame.iloc[0]
    tests = beside.tables["tests"].set_index("column")
    assert top["statistic"] == f"{tests.loc['api00', 'statistic']:.2f}"
    below = table().p_values(place="below")
    assert below.frame.iloc[:, 0].str.contains("p-value").sum() == 2
