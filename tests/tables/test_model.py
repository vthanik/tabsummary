"""``ts.model`` against R (validation/derive/model_tables.R), and its messages."""

from __future__ import annotations

import re
import warnings
from importlib import import_module
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from pilot import pilot
from reference import ADAS, ARMS, HOME, LUNG, SEX, VISITS, check, expected, line, same
from reference import text as printed

import tabular_summary as ts

BIRTH = pd.read_csv(HOME / "data/models_birth.csv")
INSURE = pd.read_csv(HOME / "data/models_insure.csv")
WINE = pd.read_csv(HOME / "data/models_wine.csv")
EFFECT = ("estimate", "conf_low", "conf_high", "p_value")
ENGINES = pytest.mark.parametrize("engine", ["pandas", "polars"])


def birth(data: Any = BIRTH, **more: Any) -> ts.Result:
    said: dict[str, Any] = {
        "kind": "logistic", "event": {"low": 1}, "predictors": ["age", "race", "smoke"],
        "reference": {"race": "white"},
    }  # fmt: skip
    return ts.model(data, **said | more)


def compare(table: ts.Result, name: str, test: str) -> int:
    """Every row of a table inside the result, with the row of R."""
    frame = table.tables[name]
    frame = frame.to_dict("records") if isinstance(frame, pd.DataFrame) else frame
    frame = frame.to_dicts() if isinstance(frame, pl.DataFrame) else frame
    for row in frame:
        level = "" if str(row["level"] or "per").startswith("per") else row["level"]
        level = level.replace(" * ", "*")
        check(row, "model_tables", f"{test} {row['column']} {level}".strip(), *EFFECT)
    return len(frame)


# ---- numbers, against R ----


@ENGINES
def test_logistic(engine: str) -> None:
    data = BIRTH if engine == "pandas" else pl.from_pandas(BIRTH)
    table = birth(data, per={"age": 5}, alone=True, means="race")
    assert compare(table, "odds ratios", "birth") == 4
    assert compare(table, "alone", "birth alone") == 4
    fit = table.tables["fit"]
    assert isinstance(fit, pd.DataFrame if engine == "pandas" else pl.DataFrame)
    for name in ("log_likelihood", "aic", "bic"):
        same(fit[name][0], expected("model_tables", "birth fit")[name], name)
    assert [fit[n][0] for n in ("rows_read", "rows_used", "events")] == [189, 189, 59]
    means = table.tables["adjusted means"]
    for i, level in enumerate(["white", "black", "other"]):
        at = [*means["level"]].index(level)
        for name in EFFECT[:3]:
            want = expected("model_tables", f"birth mean {level}")[name]
            same(means[name][at], want, f"{i} {name}")


@pytest.mark.parametrize(
    ("how", "column"), [("wald", "test"), ("likelihood ratio", "lr test")]
)
def test_overall_p(how: str, column: str) -> None:
    table = birth().p_values(how)
    found = [n for n in table.numbers.to_dict("records") if n["table"] == "tests"]
    assert len(found) == 3
    for row in found:
        want = expected("model_tables", f"birth {row['column']}")[column]
        same(row["value"], want, row["column"])


def test_interaction() -> None:
    table = birth(predictors=["race*smoke", "age"])
    assert compare(table, "odds ratios", "birth interaction") == 6
    # Where an effect holds only among some rows, the counts are of those rows.
    no = BIRTH[BIRTH["smoke"] == "no"]
    assert printed(table)[0][0] == "race, if smoke is no"
    for row in printed(table)[1:4]:
        own = no[no["race"] == row[0].strip()]
        assert [int(row[1]), int(row[2])] == [len(own), own["low"].sum()]
    heading = printed(table).index(["race * smoke", "", "", "", ""])
    assert [r[0].strip() for r in printed(table)[heading + 1 : heading + 3]] == [
        "black * yes", "other * yes",
    ]  # fmt: skip


def test_missing_predictor() -> None:
    data = BIRTH.copy()
    data.loc[data.index[::10], "age"] = np.nan
    table = birth(data)
    assert compare(table, "odds ratios", "birth missing") == 4
    assert (
        "170 of 189 rows are included in the model. Missing "
        "values: age (19)." in table._board.notes
    )


def test_cox() -> None:
    said: dict[str, Any] = {
        "kind": "cox", "time": "time", "event": {"event": 1},
        "predictors": ["sex", "age"], "levels": SEX,
    }  # fmt: skip
    table = ts.model(LUNG, **said, per={"age": 10})
    assert compare(table, "hazard ratios", "lung") == 2
    fit = line(table.tables["fit"])
    check(fit, "model_tables", "lung fit", "log_likelihood", "aic")
    strata = ts.model(LUNG, **said, strata="ecog")
    assert compare(strata, "hazard ratios", "lung strata") == 2


def test_poisson() -> None:
    table = ts.model(
        INSURE, kind="poisson", value="c", exposure="n", predictors=["car", "age"],
        reference={"car": "small"}, levels={"car": ["small", "medium", "large"]},
    )  # fmt: skip
    assert compare(table, "rate ratios", "insure") == 3
    check(
        line(table.tables["fit"]), "model_tables", "insure fit", "aic", "log_likelihood"
    )


def test_ordinal() -> None:
    table = ts.model(
        WINE, kind="ordinal", value="rating", predictors=["temp", "contact"],
        reference={"temp": "cold", "contact": "no"},
    )  # fmt: skip
    # Estimates only: errors come from the expected information, as in PROC LOGISTIC,
    # and in ordinal::clm from the observed one (see validation/FINDINGS.md).
    for column, level in [("temp", "warm"), ("contact", "yes")]:
        row = line(table.tables["odds ratios"], column=column)
        check(row, "model_tables", f"wine {column} {level}", "estimate")


def test_linear() -> None:
    table = ts.model(
        ADAS, kind="linear", value="change", predictors=["arm", "base"], means="arm",
        reference={"arm": "Placebo"}, levels={"arm": ARMS},
    )  # fmt: skip
    rows = table.tables["estimates"]
    for level, column in [("Low", "arm"), ("High", "arm"), (None, "base")]:
        own = rows[rows["column"] == column]
        row = line(own[own["level"] == level] if level else own)
        name = f"adas {column} {level or ''}".strip()
        check(row, "model_tables", name, *EFFECT)
    for arm in ARMS:
        row = line(table.tables["adjusted means"], level=arm)
        check(row, "model_tables", f"adas mean {arm}", *EFFECT[:3])
    check(line(table.tables["fit"]), "model_tables", "adas fit", "aic", "bic")


@pytest.mark.parametrize(("covariance", "short"), [("unstructured", "us"),
                                                   ("toeplitz", "toep")])  # fmt: skip
def test_mmrm(covariance: str, short: str) -> None:
    table = ts.model(
        VISITS, kind=ts.mmrm(covariance=covariance), value="change", time="visit",
        id="id", predictors=["arm*visit", "base"], means="arm", levels={"arm": ARMS},
        reference={"arm": "Placebo"},
    )  # fmt: skip
    found = table.numbers.to_dict("records")
    compared = 0
    for row in found:
        if row["table"] not in ("means", "effects") or row["level"] is None:
            continue
        where = row["within"].removeprefix("visit = ")
        middle = "mean " if row["table"] == "means" else ""
        test = f"visits {short} {middle}{where} {row['level']}"
        name = {"mean": "estimate", "difference": "estimate", "p": "p_value"}.get(
            row["statistic"]
        )
        name = name or f"conf_{row['statistic'].rpartition(' ')[2]}"
        same(row["value"], expected("model_tables", test)[name], f"{test} {name}")
        compared += 1
    assert compared == 9 * 3 + 6 * 4


# ---- the table of the plan: who stopped the pilot study early ----

STOPPED = """\
Age, per 10  254  144  1.25 (0.92, 1.69)   0.147  1.30 (0.94, 1.80)   0.109
Sex
  F          143   79  reference
  M          111   65  1.14 (0.69, 1.89)   0.597  1.08 (0.62, 1.85)   0.793
Treatment
  Placebo     86   28  reference
  Low Dose    84   59  4.89 (2.55, 9.36)  <0.001  4.91 (2.55, 9.44)  <0.001
  High Dose   84   57  4.37 (2.30, 8.32)  <0.001  4.50 (2.34, 8.64)  <0.001"""


def stopped(engine: str = "pandas", **more: Any) -> ts.Result:
    adsl = pilot("adsl", engine)
    if engine == "polars":
        arm = pl.col("TRT01A").str.replace("Xanomeline ", "")
        adsl = adsl.filter(pl.col("SAFFL") == "Y").with_columns(arm)
    else:
        adsl = adsl[adsl["SAFFL"] == "Y"]
        arm = adsl["TRT01A"].str.replace("Xanomeline ", "")
        adsl = adsl.assign(TRT01A=arm)
    said: dict[str, Any] = {
        "kind": "logistic", "event": {"DISCONFL": "Y"}, "empty": "no",
        "predictors": ["AGE", "SEX", "TRT01A"], "reference": {"TRT01A": "Placebo"},
        "per": {"AGE": 10}, "alone": True,
        "labels": {"AGE": "Age", "SEX": "Sex", "TRT01A": "Treatment"},
    }  # fmt: skip
    return ts.model(adsl, **said | more)


@ENGINES
def test_who_stopped(engine: str) -> None:
    table = stopped(engine)
    cells = [" ".join(" ".join(r).split()) for r in printed(table)]
    assert cells == [" ".join(r.split()) for r in STOPPED.splitlines()]
    assert compare(table, "odds ratios", "stopped") == 4
    assert compare(table, "alone", "stopped alone") == 4
    assert [c.spanners for c in table._board.columns] == [
        (), (), ("Alone",), ("Alone",), ("Together",), ("Together",),
    ]  # fmt: skip


def test_the_list_of_tables() -> None:
    table = stopped()
    said = [" ".join(x.split()) for x in repr(table.tables).splitlines()]
    names = [
        "numbers", "estimates", "odds ratios", "tests", "overall test", "fit",
        "goodness of fit", "goodness of fit groups", "outcome", "levels", "alone",
        "fitted", "adjusted means", "differences",
    ]  # fmt: skip
    assert said[0] == "Name What it is Rows"
    assert said[-2:] == ["", 'Take one with .tables["estimates"].']
    for row, name in zip(said[1:-2], names, strict=True):
        assert row.startswith(name)
    assert said[3] == "odds ratios Odds ratios with 95% CI 4"
    assert said[12] == "fitted not made: add fitted=True -"
    # Names of other programs find a table, but they do not stand in the list
    assert "OddsRatios" not in repr(table.tables)
    with pytest.raises(KeyError, match="Here 'OddsRatios' is called 'odds ratios'"):
        table.tables["OddsRatios"]
    with pytest.raises(KeyError, match="is called 'tests'"):
        table.tables["type3"]
    with pytest.raises(KeyError, match=r"It was not made.*add means="):
        table.tables["lsmeans"]
    with pytest.raises(KeyError, match="Did you mean 'odds ratios'"):
        table.tables["odds ratio"]


@ENGINES
def test_models_have_the_same_columns(engine: str) -> None:
    logistic = stopped(engine, fitted=True)
    linear = stopped(engine, kind="linear", event=None, empty=None, value="HEIGHTBL")
    for name in ("estimates", "tests", "overall test", "fit", "alone"):
        ours, other = logistic.tables[name], linear.tables[name]
        assert [*ours.columns] == [*other.columns]
    row = linear.tables["fit"]["events"]
    assert (row.isna() if engine == "pandas" else row.is_null()).all()
    expected_values = logistic.tables["fitted"]["expected"]
    assert len(expected_values) == 254
    assert abs(sum(expected_values) - 144) < 1e-6  # the mean of a logistic model


# ---- the subjects of a study ----


def test_from_subject_data() -> None:
    people = pd.DataFrame(
        {
            "id": range(228), "sex": np.resize([1, 2, 1], 228), "arm": "A",
            "age": np.resize(np.arange(40, 81), 228),
        }
    )  # fmt: skip
    people.loc[200:, "arm"] = None
    times = pd.DataFrame({"id": range(228), "t": np.resize(np.arange(1, 58), 228)})
    times["x"] = np.resize([0, 1, 1, 0, 1], 228)
    study = ts.subject_data(people, id="id", by="arm", labels={"age": "Age"})
    said: dict[str, Any] = {
        "kind": "cox", "time": "t", "event": {"x": 1}, "predictors": ["sex", "age"],
        "reference": {"sex": 1},
    }  # fmt: skip
    found = study.model(times, **said)
    joined = times.merge(people[people["arm"] == "A"], on="id")
    alone = ts.model(joined, **said)
    assert line(found.tables["fit"])["rows_read"] == 200
    ours, theirs = found.tables["hazard ratios"], alone.tables["hazard ratios"]
    pd.testing.assert_frame_equal(ours, theirs)
    assert printed(found)[-1][0] == "Age"
    with pytest.raises(ts.InputError, match="by= does not fit a model"):
        study.model(times, **said, by="sex")


# ---- a model that was fitted elsewhere ----


def test_statsmodels() -> None:
    smf = pytest.importorskip("statsmodels.formula.api")
    way = "low ~ C(race, Treatment('white')) + smoke + age"
    fit = smf.logit(way, BIRTH).fit(disp=0, tol=1e-12)
    table = ts.model(fit, per={"age": 5}, labels={"race": "Race"})
    assert compare(table, "odds ratios", "birth") == 4
    ours = {r[0]: r[1:] for r in printed(birth(per={"age": 5}))}
    theirs = {r[0]: r[1:] for r in printed(table)}
    assert theirs.pop("Race") == ours.pop("race")
    assert theirs == ours
    line_ = line(table.tables["fit"])
    check(line_, "model_tables", "birth fit", "aic", "bic", "log_likelihood")


def test_statsmodels_with_an_interaction() -> None:
    smf = pytest.importorskip("statsmodels.formula.api")
    fit = smf.ols("change ~ base * arm", ADAS).fit()
    labels = [r[0] for r in printed(ts.model(fit))]
    assert "arm, if base is 0" in labels
    assert "base, if arm is High" in labels


def test_lifelines() -> None:
    lifelines = pytest.importorskip("lifelines")
    data = LUNG.assign(Women=(LUNG["sex"] == 2).astype(int))
    fit = lifelines.CoxPHFitter().fit(
        data[["time", "event", "Women", "age"]], "time", "event"
    )
    found = ts.model(fit).tables["hazard ratios"]
    want = expected("model_tables", "lung sex Women")
    for name in EFFECT[:3]:
        assert abs(line(found, column="Women")[name] - want[name][0]) < 1e-3


def test_a_model_of_our_own() -> None:
    columns = {c: [*BIRTH[c]] for c in ("age", "race", "smoke")}
    fit = ts.stat.logistic([*BIRTH["low"]], columns, reference={"race": "white"})
    assert printed(ts.model(fit)) == printed(birth())


# ---- cells and steps ----


def test_columns_you_choose() -> None:
    table = birth().stats(["events (%)", "Odds ratio: odds ratio [ci]", "p"])
    assert table._board.columns[0].label == "Events (%)"
    text = table.precision(odds_ratio=".1f", p=".2f")
    women = next(r for r in printed(text) if r[0] == "  black")
    assert women[1:] == ["11 (42.3)", women[2], women[3]]
    assert len(women[2].split()[0].split(".")[1]) == 1
    for bad, message in [
        ("median", "does not fit this model, which gives odds ratios"),
        ("se", r"The one of its logarithm is in .tables\[\"estimates\"\]"),
        ("mean (ci)", "say whose: means="),
        ("n, p", "Write a list with one text for each column"),
    ]:
        with pytest.raises(ts.InputError, match=message):
            birth().stats(bad)
    with pytest.raises(ts.InputError, match="a model compares already"):
        birth().compare("white")


def test_rows_behind_and_what_a_plot_needs() -> None:
    table = birth()
    behind = table.rows_behind("black", "Events")
    own = BIRTH[(BIRTH["race"] == "black") & (BIRTH["low"] == 1)]
    pd.testing.assert_frame_equal(behind, own)
    numbers = table.numbers
    of = numbers[(numbers["column"] == "race") & (numbers["level"] == "black")]
    assert {"odds ratio", "odds ratio ci low", "odds ratio ci high", "p"} <= {
        *of["statistic"]
    }
    assert {*of.loc[of["table"] == "effects", "versus"]} == {"white"}
    assert type(table.gt()).__name__ == "GT"


# ---- mistakes it catches ----


def test_empty_or_no() -> None:
    data = BIRTH.assign(low=BIRTH["low"].map({1: "Y", 0: None}))
    match = r"low is 'Y' for 59 rows and empty for 130\..*add empty=\"no\""
    with pytest.raises(ts.InputError, match=match):
        birth(data, event={"low": "Y"})
    table = birth(data, event={"low": "Y"}, empty="no")
    assert printed(table) == printed(birth())


@pytest.mark.parametrize(
    ("said", "message"),
    [
        ({"reference": {"race": "White"}}, "Did you mean 'white'.*'?black'?, "),
        ({"reference": {"rac": "white"}}, "'rac'.*race"),
        ({"kind": "logit"}, "Did you mean 'logistic'"),
        ({"kind": None}, "'logistic' needs event=; 'cox' needs time= and event="),
        ({"exposure": "age"}, "exposure= does not fit kind='logistic'.*needs event="),
        ({"event": None}, "needs event=: the column and the value"),
        ({"event": "low"}, 'write the column and the value.*{"low": 1}'),
        ({"predictors": None}, "predictors=: name the columns"),
        ({"predictors": ["agee"]}, "Did you mean 'age'"),
        ({"per": {"race": 5}}, "per= is for numbers, and race is a category"),
        ({"per": {"lwt": 5}}, "'lwt' is not one of the predictors"),
        ({"means": "smok"}, "smok"),
        ({"alone": True, "predictors": ["race*smoke"]}, "does not fit an interaction"),
        ({"kind": "linear", "event": None, "value": "race"}, "race must hold numbers"),
    ],
)
def test_messages(said: dict[str, Any], message: str) -> None:
    with pytest.raises(ts.InputError, match=message):
        birth(**said)


def test_no_event_in_a_category() -> None:
    data = BIRTH.assign(low=BIRTH["low"].where(BIRTH["race"] != "black", 0))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ts.SummaryWarning)
        table = birth(data)
    row = next(r for r in printed(table) if r[0] == "  black")
    assert row == ["  black", "26", "0", "not estimable", ""]
    assert any("Not estimable: race 'black'" in n for n in table._board.notes)


def test_a_number_that_may_be_a_category() -> None:
    note = "is used as a number. Name it in reference= to make it a category."
    data = BIRTH.assign(site=np.resize([701, 702, 703], 189))
    table = birth(data, predictors=["age", "site"], reference=None)
    assert [n for n in table._board.notes if note in n]
    named = birth(data, predictors=["age", "site"], reference={"site": 702})
    assert not [n for n in named._board.notes if note in n]
    assert [r[0] for r in printed(named)] == ["age", "site", "  701", "  702", "  703"]


def test_one_level() -> None:
    table = birth(BIRTH.assign(one="A"), predictors=["one", "age"], reference=None)
    assert any("No comparison is possible" in n for n in table._board.notes)


def test_a_group_called_n() -> None:
    """Names of the columns do not matter, not even those the table uses."""
    names = {"race": "n", "smoke": "p", "age": "estimate", "low": "level"}
    table = birth(
        BIRTH.rename(columns=names), event={"level": 1},
        predictors=["estimate", "n", "p"], reference={"n": "white"},
        labels={v: k for k, v in names.items()},
    )  # fmt: skip
    assert printed(table) == printed(birth())


# ---- options and answers that the tables above do not use ----

LUNG_COX: dict[str, Any] = {
    "time": "time", "event": {"event": 1}, "predictors": ["sex", "age"], "levels": SEX,
}  # fmt: skip


def same_effects(table: ts.Result, fit: Any) -> None:
    """Every effect and test of the table is the one of the fit of ``ts.stat``."""
    name = next(k for k in table.tables if k.endswith("ratios"))
    found = table.tables[name].to_dict("records")
    assert len(found) == len(fit.ratios) > 0
    for ours, theirs in zip(found, fit.ratios, strict=True):
        for one in EFFECT:
            assert ours[one] == getattr(theirs, one)
    tests = table.tables["tests"]["p_value"].tolist()
    assert tests == [t.p_value for t in fit.tests]


@pytest.mark.parametrize(
    ("name", "options"),
    [
        ("logistic", {"method": "firth"}),
        ("logistic", {"ci": "profile", "test": "likelihood ratio"}),
        ("cox", {"ties": "breslow"}),
        ("cox", {"ci": "profile", "test": "likelihood ratio"}),
        ("ordinal", {"ci": "profile", "test": "likelihood ratio"}),
        ("poisson", {"scale": "pearson"}),
        ("negative_binomial", {"test": "likelihood ratio"}),
    ],
)
def test_options_reach_the_model(name: str, options: dict[str, Any]) -> None:
    """The functions of ``ts.stat`` have their own tests against R."""
    kind, fit = getattr(ts, name)(**options), getattr(ts.stat, name)
    plain: Any
    if name == "cox":
        data = {"sex": LUNG["sex"].map({1: "Men", 2: "Women"}), "age": LUNG["age"]}
        more = {"reference": {"sex": "Men"}, "levels": {"sex": ["Men", "Women"]}}
        own = fit(LUNG["time"], LUNG["event"], data, **more, **options)
        plain = fit(LUNG["time"], LUNG["event"], data, **more)
        table = ts.model(LUNG, kind=kind, **LUNG_COX, reference={"sex": "Men"})
    else:
        if name == "logistic":
            frame, y, columns = BIRTH, {"event": {"low": 1}}, ["age", "lwt"]
        elif name == "ordinal":
            frame = WINE.assign(judge=WINE["judge"].astype(float))
            y, columns = {"value": "rating"}, ["judge"]
        else:
            frame, y, columns = INSURE, {"value": "c"}, ["age"]
        outcome = frame["low" if name == "logistic" else y["value"]]
        data = {c: frame[c].astype(float) for c in columns}
        own, plain = fit(outcome, data, **options), fit(outcome, data)
        table = ts.model(frame.assign(**data), kind=kind, predictors=columns, **y)
    same_effects(table, own)
    changed = [r.as_dict() for r in own.ratios] != [r.as_dict() for r in plain.ratios]
    assert changed or own.tests != plain.tests


def test_adjusted_means_weigh_as_in_the_data() -> None:
    said: dict[str, Any] = {
        "value": "change", "predictors": ["arm", "old"], "means": "arm",
    }  # fmt: skip
    data = ADAS.assign(old=ADAS["site"] > 703)
    for weights, share in (("equal", 0.5), ("observed", data["old"].mean())):
        table = ts.model(data, kind=ts.linear(weights=weights), **said)
        x = np.c_[
            np.ones(len(data)), data["arm"] == "Low", data["arm"] == "High", data["old"]
        ]
        b = np.linalg.lstsq(x.astype(float), data["change"], rcond=None)[0]
        found = line(table.tables["adjusted means"], level="High")["estimate"]
        assert found == pytest.approx(b[0] + b[2] + share * b[3], abs=1e-9)


def test_means_of_an_interaction() -> None:
    """A mean of each arm at the mean of ``base``, from least squares by hand."""
    data = ADAS.assign(old=np.where(ADAS["site"] > 703, "B", "A"))
    table = ts.model(
        data, kind="linear", value="change", predictors=["arm*old", "base"],
        means="arm*old",
    )  # fmt: skip
    cells = [(a, o) for a in ARMS for o in "AB"]
    x = np.array([(data["arm"] == a) & (data["old"] == o) for a, o in cells], float)
    x = np.c_[x.T, data["base"] - data["base"].mean()]
    want = np.linalg.lstsq(x, data["change"], rcond=None)[0]
    rows = {r[0].strip(): r[2] for r in printed(table) if r[2]}
    for (arm, old), mean in zip(cells, want, strict=False):
        assert rows[f"{arm} * {old}"].split(" (")[0] == f"{mean:.1f}"


def test_a_cox_model_with_two_strata() -> None:
    table = ts.model(LUNG, kind="cox", **LUNG_COX, strata=["ecog", "part"])
    row = line(table.tables["hazard ratios"], column="sex")
    check(row, "tables", "hazard ratio two strata", *EFFECT)
    assert "Stratified by ecog and part." in table.notes


def test_adjusted_rates_print_with_the_decimals_that_they_need() -> None:
    table = ts.model(
        INSURE, kind="poisson", value="c", exposure="n", predictors=["car"],
        means="car",
    )  # fmt: skip
    cells = {r[0].strip(): r for r in printed(table)}
    for car, own in INSURE.groupby("car"):
        rate = own["c"].sum() / own["n"].sum()
        printed_rate = float(cells[str(car)][3].split(" (")[0])
        assert printed_rate == pytest.approx(rate, rel=0.01)


def test_likelihood_ratio_tests_alone_and_together() -> None:
    table = birth(alone=True).p_values("likelihood ratio")

    def depth(*names: str) -> float:
        data = BIRTH.assign(one=np.arange(189) % 2)
        fit = birth(data, predictors=[*names], reference=None).tables["fit"]
        return float(line(fit)["log_likelihood"])

    share = BIRTH["low"].mean()
    empty = 189 * (share * np.log(share) + (1 - share) * np.log(1 - share))
    alone = 2 * (depth("race") - empty)
    together = 2 * (depth("age", "race", "smoke") - depth("age", "smoke"))
    row = next(r for r in printed(table) if r[0] == "race")
    # A chi-square with 2 degrees of freedom has the tail exp(-x / 2)
    want = [f"{np.exp(-x / 2):.3f}" for x in (alone, together)]
    assert [c for c in row[1:] if c] == want


def test_rows_with_another_value_are_left_out_and_told() -> None:
    table = birth(levels={"race": ["white", "black"]})
    own = birth(BIRTH[BIRTH["race"] != "other"])
    ours, theirs = ({r[0]: r[1:] for r in printed(t)} for t in (table, own))
    assert ours == theirs
    assert "Excluded: 67 rows with another value of race." in table.notes
    assert "122 of 189 rows are included in the model." in table.notes


def test_the_reference_by_the_value_in_the_data() -> None:
    code = BIRTH["race"].map({"white": 1, "black": 2, "other": 3})
    table = birth(
        BIRTH.assign(race=code), levels={"race": {"white": 1, "black": 2, "other": 3}},
        reference={"race": 1},
    )  # fmt: skip
    ours = {r[0].strip(): r[1:] for r in printed(table)}
    assert ours == {r[0].strip(): r[1:] for r in printed(birth())}


def test_a_yes_or_no_is_compared_with_no() -> None:
    data = BIRTH.assign(smoke=BIRTH["smoke"] == "yes")
    row = line(birth(data).tables["odds ratios"], column="smoke")
    want = line(birth().tables["odds ratios"], column="smoke")
    assert (row["level"], row["reference"]) == ("Yes", "No")
    assert row["estimate"] == pytest.approx(want["estimate"], rel=1e-9)


def test_an_event_of_several_values() -> None:
    table = birth(event={"race": ["black", "other"]}, predictors=["age"], reference={})
    assert printed(table)[0][1:3] == ["189", str((BIRTH["race"] != "white").sum())]
    assert "Event: race = black or other." in table.notes


def test_what_only_the_subjects_know() -> None:
    data = LUNG.assign(who=range(len(LUNG)))
    order = ["c", "a", "b"]
    people = ts.subject_data(data, id="who", by="sex", levels=SEX | {"part": order})
    said: dict[str, Any] = {
        "kind": "cox", "time": "time", "event": {"event": 1}, "predictors": ["part"],
        "reference": {"part": "a"},
    }  # fmt: skip
    table = people.model(data[["who", "time", "event"]], **said)
    own = ts.model(data, **said, levels={"part": order})
    assert printed(table) == printed(own)
    # Without an order in levels= the values stand as in the table of the subjects
    data["part"] = pd.Categorical(data["part"], order)
    people = ts.subject_data(data, id="who", by="sex", levels=SEX)
    assert printed(people.model(data[["who", "time", "event"]], **said)) == printed(own)


@pytest.mark.parametrize(
    ("said", "message"),
    [
        ({"predictors": ["day"], "reference": None}, "day is a date. Make a number"),
        (
            {"levels": {"race": {"any": ["black", "white"], "w": ["white"]}}},
            "a value of race belongs to two names",
        ),
        (
            {"kind": "ordinal", "event": None, "value": "race", "predictors": ["age"],
             "reference": None},
            r"say the order of race .* levels=\{'race': \['black', 'other', 'white'\]",
        ),
        (
            {"kind": "cox", "time": "less", "reference": None, "predictors": ["age"]},
            r"less is negative in 1 row \(-1\). Times start at 0",
        ),
        (
            {"kind": "cox", "time": ["age", "lwt"], "reference": None},
            "time=: name one column",
        ),
    ],
)  # fmt: skip
def test_more_messages(said: dict[str, Any], message: str) -> None:
    data = BIRTH.assign(day=pd.Timestamp("2026-01-01"), less=range(-1, 188))
    with pytest.raises(ts.InputError, match=message):
        birth(data, **said)


def test_steps_that_a_model_does_not_have() -> None:
    linear = ts.model(ADAS, kind="linear", value="change", predictors=["arm"])
    for step, message in [
        (lambda: birth().stats([len]), "no single values for your function"),
        (lambda: birth().stats({"race": "n"}), "every predictor has the same columns"),
        (lambda: birth().precision(".2f"), r"for example odds_ratio='\.3g'"),
        (lambda: birth().p_values({"race": "wald"}), "write nothing, "),
        (lambda: birth().p_values("chi-square"), "must be one of 'wald'"),
        (lambda: linear.p_values("likelihood ratio"), "'linear' has F tests"),
        (
            lambda: ts.model(
                VISITS, kind="mmrm", value="change", time="visit", id="id",
                predictors=["arm*visit"], alone=True,
            ),
            "alone= does not fit an MMRM",
        ),
    ]:  # fmt: skip
        with pytest.raises(ts.InputError, match=message):
            step()


def test_expected_values_of_every_row() -> None:
    data = ADAS.assign(base=ADAS["base"].where(ADAS.index != 1))
    table = ts.model(
        data, kind="linear", value="change", predictors=["base"], fitted=True
    )  # fmt: skip
    found, used = table.tables["fitted"], data[data["base"].notna()]
    slope, start = np.polyfit(used["base"], used["change"], 1)
    want = start + slope * used["base"]
    assert found["row"].tolist() == used.index.tolist()  # row 1 is not there
    assert found["expected"].to_numpy() == pytest.approx(want.to_numpy())
    left = used["change"] - want
    assert found["residual"].to_numpy() == pytest.approx(left.to_numpy())


def test_a_model_fitted_elsewhere_has_no_test_of_all_categories() -> None:
    smf = pytest.importorskip("statsmodels.formula.api")
    fit = smf.logit("low ~ race", BIRTH).fit(disp=0)
    with pytest.raises(ts.InputError, match="was fitted elsewhere"):
        ts.model(fit).p_values()


def visits(**more: Any) -> ts.Result:
    said: dict[str, Any] = {
        "kind": "mmrm", "value": "change", "time": "visit", "id": "id",
        "predictors": ["arm*visit", "base"], "levels": {"arm": ARMS},
        "reference": {"arm": "Placebo"},
    }  # fmt: skip
    return ts.model(VISITS, **said | more)


def test_the_means_of_an_mmrm_at_each_visit() -> None:
    want = printed(visits(means="arm"))
    assert all(r[2] for r in want if r[1])
    for means in ("arm*visit", "visit * arm"):
        assert printed(visits(means=means)) == want
    # the mean of a visit is over all arms, so it has no place beside an arm
    table = visits(means="visit")
    rows = {r[0].strip(): r[2] for r in printed(table) if r[2]}
    for row in table.tables["adjusted means"].to_dict("records"):
        assert rows[row["level"]].startswith(f"{row['estimate']:.1f} (")
    assert len(rows) == VISITS["visit"].nunique()


def test_a_slope_does_not_push_the_other_numbers_apart() -> None:
    table = ts.model(
        ADAS, kind="linear", value="change", predictors=["arm", "base"], means="arm",
        levels={"arm": ARMS},
    )  # fmt: skip
    shown = str(table).replace("\u00a0", " ")
    for level in ("Low", "High", "base"):  # as in the cell, without holes
        assert table.cell(level, "Difference") in shown
    lines = {r.label: r.line for r in table._board.rows}
    assert lines["Placebo"] == lines["Low"] == lines["High"] != lines["base"]
    # with the same decimals all numbers stand below each other
    assert len({r.line for r in table.precision(".1f")._board.rows}) == 1


def test_what_a_kind_does_not_have_is_said() -> None:
    cox = {"kind": "cox", **LUNG_COX}
    grades = {"kind": "ordinal", "value": "ecog", "predictors": ["sex"]}
    for said, name in ((cox, "cox"), (grades, "ordinal")):
        with pytest.raises(ts.InputError, match=f"fitted=.*{name!r}.*Leave it out"):
            ts.model(LUNG, fitted=True, **said)
        table = ts.model(LUNG, means="sex", **said | {"levels": SEX})
        assert "differences" in table.tables
        with pytest.raises(ts.InputError, match=f"{name!r} has no adjusted means"):
            table.stats("mean (ci)")


def test_the_means_of_an_interaction_have_a_heading_of_their_own() -> None:
    for said, words in (
        ({"kind": "logistic", "event": {"low": 1}}, "adjusted %"),
        ({"kind": "linear", "event": None, "value": "bwt"}, "adjusted mean"),
    ):
        table = birth(predictors=["race*smoke"], means="race*smoke", **said)
        heads = [r[0] for r in printed(table) if not any(r[1:])]
        assert heads[-2:] == ["race * smoke", f"race * smoke, {words}"]
        assert table.cell(f"race * smoke, {words} > black * no", words.capitalize())
    # without the interaction in the model there is only one block
    table = birth(means="race*smoke")
    assert [r[0] for r in printed(table) if not any(r[1:])][-1] == "race * smoke"


def test_an_outcome_that_levels_does_not_name_is_told() -> None:
    table = ts.model(
        BIRTH, kind="ordinal", value="race", predictors=["age"],
        levels={"race": ["white", "black"]},
    )  # fmt: skip
    assert "Excluded: 67 rows with another value of race." in table.notes
    assert "122 of 189 rows are included in the model." in table.notes


def test_a_reference_without_an_event_is_named() -> None:
    data = BIRTH.assign(low=BIRTH["low"].where(BIRTH["race"] != "white", 0))
    note = (
        "race 'white': none of the subjects had the event. It is the reference, so no "
        "effect of race is estimable."
    )
    with pytest.warns(UserWarning) as said:
        table = birth(data)
        assert note in table.notes
    assert any(str(w.message).startswith(note) for w in said)
    with pytest.warns(UserWarning) as said:
        table = ts.model(
            data, kind="poisson", value="low", predictors=["race"],
            reference={"race": "white"},
        )  # fmt: skip
        own = "'white': none of the subjects had the event"
        note = note.replace(own, "'white' has no events")
        assert note in table.notes
    with pytest.warns(UserWarning) as said:
        table = ts.model(
            data, kind="cox", time="age", event={"low": 1}, predictors=["race"],
            reference={"race": "white"},
        )  # fmt: skip
        assert note in table.notes


def test_names_have_a_capital_and_words_have_none() -> None:
    last = [
        birth(kind=ts.logistic(ci="profile")).notes[-2],
        ts.model(LUNG, **LUNG_COX, kind=ts.cox(ties="exact", ci="profile")).notes[-2],
        ts.model(LUNG, **LUNG_COX, kind=ts.cox(ties="breslow")).notes[-2],
        ts.model(
            INSURE, kind=ts.poisson(scale="pearson"), value="c", predictors=["car"]
        ).notes[-2],
        visits(kind=ts.mmrm(covariance="heterogeneous toeplitz")).notes[1],
        visits(kind=ts.mmrm(covariance="ar(1)")).notes[1],
    ]
    for text, words in zip(
        last,
        [
            "Logistic regression, profile likelihood confidence limits",
            "Cox model, exact method for ties, profile likelihood confidence limits",
            "Cox model, Breslow method for ties, Wald confidence limits",
            "scaled by the Pearson statistic",
            "heterogeneous Toeplitz covariance",
            "AR(1) covariance",
        ],
        strict=True,
    ):
        assert words in text


def test_a_difference_of_slopes_has_the_decimals_that_it_needs() -> None:
    table = ts.model(
        ADAS, kind="linear", value="change", predictors=["arm*base"],
        levels={"arm": ARMS},
    )  # fmt: skip
    found = table.tables["estimates"]
    for name, where in (
        ("base, if arm is Placebo", {"column": "base"}),
        ("Low * base", {"column": "arm*base", "level": "Low"}),
    ):
        shown = table.cell(name, "Difference").split(" (")[0]
        assert float(shown) == pytest.approx(line(found, **where)["estimate"], rel=0.05)
        assert len(shown.partition(".")[2]) >= 2


# ---- sums of squares, variance inflation, ROC area, Hosmer and Lemeshow ----

FITNESS = pd.read_csv(HOME / "data/models_fitness.csv")
REMISSION = pd.read_csv(HOME / "data/models_remission.csv")
TWO_WAY = pd.read_csv(HOME / "data/models_two_way.csv")
SUMS = {"df": "df", "sum_of_squares": "ss", "mean_square": "ms", "statistic": "f"}


def two_way(**more: Any) -> ts.Result:
    levels = {"drug": [1, 2, 3, 4], "disease": [1, 2, 3]}
    said: dict[str, Any] = {"predictors": ["drug*disease"], "levels": levels}
    return ts.model(TWO_WAY, kind="linear", value="y", **said | more)


def fitness() -> ts.Result:
    names = ["runtime", "age", "weight", "runpulse", "maxpulse", "restpulse"]
    return ts.model(FITNESS, kind="linear", value="oxygen", predictors=names)


def check_overall(table: ts.Result, test: str) -> None:
    """The three rows of the analysis of variance that SAS printed."""
    want = expected("fuller", test)
    rows = table.tables["overall test"]
    assert rows["column"].tolist() == ["all predictors", "residual", "total"]
    for name, short in (
        ("all predictors", "model"), ("residual", "residual"), ("total", "total"),
    ):  # fmt: skip
        row = line(rows, column=name)
        for column, word in SUMS.items():
            if f"{short} {word}" in want:
                same(row[column], want[f"{short} {word}"], f"{name} {column}")
            else:
                assert pd.isna(row[column]), f"{name} {column}"


def test_sums_of_squares_of_an_analysis_of_variance() -> None:
    table, want = two_way(), expected("fuller", "two way")
    check_overall(table, "two way")
    tests = table.tables["tests"]
    assert len(tests) == 3
    for name, term in (
        ("drug", "drug"), ("disease", "disease"), ("drug*disease", "drug:disease"),
    ):  # fmt: skip
        row = line(tests, column=name)
        same(row["sum_of_squares"], want[f"{term} ss"], name)
        same(row["mean_square"], want[f"{term} ms"], name)
    fit = line(table.tables["fit"])
    for name in ("r_squared", "residual_sd"):
        same(fit[name], want[name], name)


def test_a_regression_has_the_numbers_that_proc_reg_prints() -> None:
    table = fitness()
    check_overall(table, "fitness")
    names = ("residual_sd", "r_squared", "adjusted_r_squared")
    check(line(table.tables["fit"]), "fuller", "fitness", *names)
    rows = table.tables["estimates"]
    want = expected("fuller", "fitness vif")
    for name, number in want.items():
        same(line(rows, column=name)["vif"], number, name)
    assert pd.isna(line(rows, column="intercept")["vif"])
    # One column at a time, the type 3 test is the t test of its coefficient
    tests = table.tables["tests"].set_index("column")
    slopes = rows.set_index("column")
    ms = line(table.tables["overall test"], column="residual")["mean_square"]
    for name in want:
        t = slopes.loc[name, "statistic"]
        assert tests.loc[name, "sum_of_squares"] == pytest.approx(t * t * ms)


def test_all_levels_of_a_category_share_one_variance_inflation() -> None:
    said: dict[str, Any] = {
        "kind": "linear", "event": None, "value": "bwt", "per": {"age": 5},
    }  # fmt: skip
    table = birth(**said)
    rows, want = table.tables["estimates"], expected("fuller", "birth vif")
    found = rows[rows["column"] == "race"]["vif"].tolist()
    assert len(found) == 2 and found[0] == found[1]
    same(found[0], want["race"], "race")
    for name in ("age", "smoke"):
        same(line(rows, column=name)["vif"], want[name], name)
    names = ("r_squared", "adjusted_r_squared", "residual_sd")
    check(line(table.tables["fit"]), "fuller", "birth fit", *names)
    for row in table.tables["tests"].to_dict("records"):
        want_ss = expected("fuller", "birth fit")[f"{row['column']} ss"]
        same(row["sum_of_squares"], want_ss, row["column"])
    apart = two_way(predictors=["drug", "disease"]).tables["estimates"]
    for name, number in expected("fuller", "two way vif").items():
        same(apart[apart["column"] == name]["vif"].iloc[0], number, name)


def test_a_predictor_that_says_the_same_as_another_has_no_inflation() -> None:
    data = FITNESS.assign(twice=FITNESS["age"] * 2)
    names = ["age", "twice", "weight"]
    with pytest.warns(UserWarning, match="linear combinations of the others"):
        table = ts.model(data, kind="linear", value="oxygen", predictors=names)
        rows = table.tables["estimates"].set_index("column")
    assert rows.loc[["age", "twice"], "estimate"].isna().all()
    assert rows.loc[["age", "twice"], "vif"].isna().all()
    # Without the copy it is the squared correlation of the two that are left
    r = FITNESS["age"].corr(FITNESS["weight"])
    assert rows.loc["weight", "vif"] == pytest.approx(1 / (1 - r * r))


def test_a_model_that_leaves_no_error() -> None:
    data = pd.DataFrame({"x": [1.0, 2, 3, 4], "y": [2.0, 4, 6, 8]})
    table = ts.model(data, kind="linear", value="y", predictors=["x"])
    rows = table.tables["overall test"].set_index("column")
    assert rows.loc["residual", "sum_of_squares"] == 0
    assert rows.loc["total", "sum_of_squares"] == pytest.approx(20)
    row = line(table.tables["tests"])
    assert (row["df"], row["sum_of_squares"]) == (1, pytest.approx(20))
    full = ts.model(data[:2], kind="linear", value="y", predictors=["x"])
    row = line(full.tables["fit"])
    assert pd.isna(row["adjusted_r_squared"]) and pd.isna(row["residual_sd"])
    assert pd.isna(full.tables["overall test"]["mean_square"][1])


def check_hosmer(table: ts.Result, test: str) -> None:
    check(line(table.tables["fit"]), "fuller", test, "roc_area", "r_squared")
    row = line(table.tables["goodness of fit"])
    check(row, "fuller", test, "statistic", "df", "p_value")
    check_groups(table, test)


def check_groups(table: ts.Result, test: str) -> None:
    groups = table.tables["goodness of fit groups"]
    want = expected("fuller", f"{test} groups")
    assert groups["group"].tolist() == [*range(1, len(groups) + 1)]
    kinds = {name.rpartition(" ")[0] for name in want}
    assert len(want) == len(kinds) * len(groups)
    for name, number in want.items():
        column, _, group = name.rpartition(" ")
        same(groups[column][int(group) - 1], number, name)
    for n, yes, no in (
        ("rows", "events", "no_events"),
        ("rows", "expected_events", "expected_no_events"),
    ):
        assert (groups[yes] + groups[no]).tolist() == pytest.approx(groups[n].tolist())


def remission() -> ts.Result:
    said: dict[str, Any] = {"kind": "logistic", "event": {"remiss": 1}}
    return ts.model(REMISSION, **said, predictors=["cell", "li", "temp"])


def test_hosmer_and_lemeshow_as_sas_printed_it() -> None:
    table = remission()
    row = line(table.tables["goodness of fit"])
    check(row, "fuller", "remission", "statistic", "df", "p_value")
    check(line(table.tables["fit"]), "fuller", "remission", "roc_area")
    check_groups(table, "remission")


def test_hosmer_and_lemeshow_with_many_equal_probabilities() -> None:
    check_hosmer(remission(), "remission R")
    check_hosmer(birth(), "birth logistic")
    check_hosmer(birth(predictors=["race", "smoke"]), "birth ties")
    people = pd.read_csv(HOME / "data/models_disease.csv")
    said: dict[str, Any] = {"kind": "logistic", "event": {"sick": 1}}
    table = ts.model(people, **said, predictors=["age"])
    check_hosmer(table, "disease R")
    check(line(table.tables["fit"]), "fuller", "disease", "r_squared")
    # The order of the rows says nothing, although equal probabilities stand there
    mixed = birth(BIRTH.sample(frac=1, random_state=1), predictors=["race", "smoke"])
    check_hosmer(mixed, "birth ties")


def test_a_small_last_group_joins_the_one_before() -> None:
    """SAS/STAT 15.1, LOGISTIC: "If the final group has frequency < F / (2G)"."""
    many = [4, 4, 4, 4, 4, 5, 5, 5, 4, 1]  # 40 rows: 4 for each group, at least 2
    x = np.repeat(np.arange(10), many)
    sick = (np.arange(40) % 3 < 1 + x // 4).astype(int)
    said: dict[str, Any] = {"kind": "logistic", "event": {"sick": 1}}
    table = ts.model(pd.DataFrame({"x": x, "sick": sick}), **said, predictors=["x"])
    groups = table.tables["goodness of fit groups"]
    assert groups["rows"].tolist() == [4, 4, 4, 4, 4, 5, 5, 5, 5]
    assert line(table.tables["goodness of fit"])["df"] == 7


def test_two_groups_are_too_few_for_hosmer_and_lemeshow() -> None:
    table = birth(predictors=["smoke"], reference=None)
    row = line(table.tables["goodness of fit"])
    assert pd.isna(row["statistic"]) and pd.isna(row["p_value"])
    assert len(table.tables["goodness of fit groups"]) == 2


def test_goodness_of_fit_where_a_level_tells_the_event() -> None:
    """The rows without a finite coefficient count with their own outcome."""
    data = BIRTH.assign(low=np.where(BIRTH["race"] == "black", 0, BIRTH["low"]))
    with pytest.warns(UserWarning, match="Not estimable: race 'black'"):
        table = birth(data)
        groups = table.tables["goodness of fit groups"]
    assert groups["rows"].sum() == 189
    assert groups["expected_events"].sum() == pytest.approx(data["low"].sum())
    fit = line(table.tables["fit"])
    assert 0.5 < fit["roc_area"] < 1 and 0 < fit["r_squared"] < 1


def test_the_fit_has_one_set_of_columns_for_all_kinds() -> None:
    cox = ts.model(
        LUNG, kind="cox", time="time", event={"event": 1}, predictors=["age"]
    )
    new = ["r_squared", "adjusted_r_squared", "residual_sd", "roc_area"]
    for table, full in (
        (cox, []), (fitness(), new[:3]), (birth(), ["r_squared", "roc_area"]),
    ):  # fmt: skip
        row = line(table.tables["fit"])
        assert [*row][-4:] == new
        assert [name for name in new if not pd.isna(row[name])] == full
    for name in ("estimates", "tests", "overall test"):
        assert [*cox.tables[name]] == [*fitness().tables[name]]
    assert "goodness of fit" not in cox.tables


def test_tables_that_cost_time_wait_until_somebody_asks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = []
    for home, name in (("logistic", "hosmer_lemeshow"), ("linear", "inflation")):
        module = import_module(f"tabular_summary.stat.{home}")
        own = getattr(module, name)

        def counted(*args: Any, own: Any = own, name: str = name) -> Any:
            asked.append(name)
            return own(*args)

        monkeypatch.setattr(module, name, counted)
    table, other = birth(), fitness()
    str(table), str(other)
    assert asked == []
    for _ in range(2):
        table.tables["goodness of fit"], other.tables["estimates"]
    assert asked == ["hosmer_lemeshow", "inflation"]


def test_the_page_of_names_knows_every_table() -> None:
    """The names of SAS and R stand in the documentation, and not in the list."""
    page = Path(__file__).parents[2] / "docs" / "guide" / "names.md"
    if not page.exists():
        pytest.skip("the documentation is not here")
    text = page.read_text()
    data = pd.DataFrame(
        {"g": [*"aabb"] * 5, "x": range(20), "t": range(1, 21), "e": [1, 0] * 10}
    )
    results = [
        ts.survival(data, time="t", event={"e": 1}, by="g").compare("a").p_values(),
        ts.model(data, kind="cox", time="t", event={"e": 1}, predictors=["x"]),
        ts.model(data, kind="linear", value="x", predictors=["g"], means="g"),
        ts.model(data, kind="logistic", event={"e": 1}, predictors=["x"]),
        ts.crosstab(data, "g", "e"),
        ts.describe(data),
    ]
    for result in results:
        for name, one in result._board.tables.items():
            for sas in re.findall(r"[A-Z]\w+", one.get("sas") or ""):
                if sas != "SAS":
                    assert re.search(rf"`{name}` \|.*`{sas}`", text), (name, sas)


def test_logarithms_give_ratios_of_geometric_means() -> None:
    """The numbers of the fit are compared with R in tests/stat/test_linear.py."""
    data = pd.DataFrame(
        {
            "subject": [f"S{i}" for i in range(6) for _ in "12"],
            "drug": ["Ref", "Test", "Test", "Ref"] * 3,
            "auc": [63.1, 70.1, 49.8, 47.4, 92.9, 91.8, 77.0, 69.8, 132, 128, 98, 91],
        }
    )
    said: dict[str, Any] = {"value": "auc", "predictors": ["subject", "drug"],
                            "reference": {"drug": "Ref"}, "means": "drug"}  # fmt: skip
    table = ts.model(data, kind=ts.linear(log=True), confidence=0.9, **said)
    assert [c.label for c in table._board.columns][1:3] == [
        "Adjusted geometric mean (90% CI)",
        "Mean ratio (90% CI)",
    ]
    ratio = table.tables["differences"].iloc[0]
    found = table.cell("drug > Test", "Mean ratio")
    low, high = ratio["conf_low"], ratio["conf_high"]
    assert found == f"{ratio['estimate']:.2f} ({low:.2f}, {high:.2f})"
    assert table.notes[0].startswith("Linear model of the logarithms, type 3 F tests")
    # The ratio of two geometric means of the same subjects, by hand
    logs = data.assign(auc=np.log(data["auc"])).pivot(index="subject", columns="drug")
    by_hand = (logs["auc", "Test"] - logs["auc", "Ref"]).mean()
    assert np.log(ratio["estimate"]) == pytest.approx(by_hand)
    plain = ts.model(data, kind=ts.linear(), **said)
    assert "Adjusted mean (95% CI)" in str(plain)
    assert "logarithms" not in str(plain)


def test_show_hides_the_other_predictors() -> None:
    full, short = birth(), birth(show=["race"])
    assert [r for r in str(short).splitlines() if r.startswith("smoke")] == []
    assert "Other terms in the model: age, smoke." in short.notes
    assert not any("Other terms" in note for note in full.notes)
    for level in ("black", "other"):
        assert short.cell(level, "Odds ratio") == full.cell(level, "Odds ratio")
    assert len(short.tables["odds ratios"]) == len(full.tables["odds ratios"])
    alone = birth(show="smoke", alone=True).p_values()
    assert "Alone" in str(alone) and "race" not in str(alone).split("Other terms")[0]


def test_show_takes_an_interaction_and_a_fitted_model() -> None:
    both = birth(predictors=["age", "race*smoke"], show=["race*smoke"])
    assert "Other terms in the model: age, race, smoke." in both.notes
    logit = import_module("statsmodels.formula.api").logit
    fit = logit("low ~ age + smoke", BIRTH).fit(disp=0)
    assert "Other terms in the model: age." in ts.model(fit, show="smoke").notes


def test_show_stops_with_help() -> None:
    with pytest.raises(ts.InputError, match="'rice' is not one of the predictors"):
        birth(show="rice").notes  # noqa: B018
    with pytest.raises(ts.InputError, match="name a predictor"):
        birth(show=[]).notes  # noqa: B018
