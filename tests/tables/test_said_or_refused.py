"""A word that a table cannot follow is refused, and never changes a number unseen."""

import re
from pathlib import Path

import pandas as pd
import pytest

import tabsummary as ts

DATA = Path(__file__).parents[2] / "docs" / "examples" / "data"


def read(name):
    return pd.read_csv(DATA / f"{name}.csv")


@pytest.fixture(scope="module")
def adsl():
    return read("adsl")


@pytest.fixture(scope="module")
def safety(adsl):
    return ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})


@pytest.fixture(scope="module")
def cancer():
    return ts.subject_data(read("cancer_adsl"), id="USUBJID", by="TRT01P")


def small():
    return pd.DataFrame(
        {
            "arm": ["A"] * 6 + ["B"] * 6,
            "x": [1.0, 2, 3, 5, 4, 8, 4, 6, 7, 9, 12, 11],
            "z": [3.0, 1, 4, 1, 5, 9, 2, 6, 5, 3, 5, 8],
            "sex": ["F", "M"] * 6,
        }
    )


def notes(table):
    return " ".join(table.notes)


# ---- the order of the rows


def test_sort_by_a_number_does_not_depend_on_the_order_of_the_file(safety):
    events = read("adae")
    printed = [
        safety.counts(data, {"AEDECOD": "AE"}, sort="ASTDY", at_least="15%")
        .frame["label"]
        .tolist()
        for data in (events, events.iloc[::-1])
    ]
    assert printed[0] == printed[1]
    first = events[events["USUBJID"].isin(read("adsl").query("SAFFL == 'Y'").USUBJID)]
    first = first.groupby("AEDECOD")["ASTDY"].min()
    days = [first[one.strip()] for one in printed[0] if one.strip() in first.index]
    assert len(days) > 2 and days == sorted(days)


# ---- describe


@pytest.mark.parametrize(
    "said", [{"sort": "alphabet"}, {"ascending": False}, {"at_least": "50%"}]
)
def test_describe_of_one_column_refuses_words_of_the_overview(adsl, said):
    with pytest.raises(ts.InputError, match="levels="):
        ts.describe(adsl, "RACE", **said)


# ---- survival


def test_an_empty_cell_cannot_be_the_event(adsl):
    for want in (None, ["Death", None]):
        with pytest.raises(ts.InputError, match="empty cell"):
            ts.survival(adsl, time="TRTDURD", event={"DCSREAS": want})


# ---- numbers from another program


def test_from_numbers_prints_the_label_of_the_rows():
    numbers = pd.DataFrame({"event": ["Fall"], "arm": ["Placebo"], "n": [2]})
    for said in (
        {"rows": {"event": "Adverse event"}},
        {"rows": "event", "labels": {"event": "Adverse event"}},
    ):
        table = ts.from_numbers(numbers, columns="arm", **said).stats("{n}")
        assert "Adverse event" in str(table)
    plain = ts.from_numbers(numbers, rows="event", columns="arm").stats("{n}")
    assert "event" not in str(plain)


def test_a_wrong_name_of_a_visit_lists_the_names(safety):
    with pytest.raises(ts.InputError, match=r"never holds .Week 99."):
        safety.over_time(
            read("adlb"), "AVAL", time="AVISIT", where={"PARAMCD": "ALT"}, at="Week 99"
        )


# ---- texts


def test_texts_never_change_a_number():
    frame = pd.DataFrame({"arm": ["A", "A", "B"], "score": [1, 2, 1]})
    table = ts.summary(
        frame, ["score"], by="arm", levels={"score": [1, 2]}
    ).stats(categories="n")
    changed = table.texts({"1": "1 (mild)"}).frame
    assert "1 (mild)" in [one.strip() for one in changed["label"]]
    before = table.frame.drop(columns="label").to_numpy().tolist()
    assert changed.drop(columns="label").to_numpy().tolist() == before


# ---- statistics


@pytest.mark.parametrize("cell", ["cv (ci)", "se (ci)", "iqr (ci)", "min (ci)"])
def test_no_interval_under_a_statistic_without_one(cell):
    with pytest.raises(ts.InputError, match="interval"):
        ts.summary(small(), ["x"], by="arm").stats(cell)


def test_intervals_that_belong_to_a_centre_stay():
    table = ts.summary(small(), ["x"], by="arm")
    for cell in ("mean (sd) [ci]", "median (ci)", ["mean (sd)", "median", "ci"]):
        table.stats(cell)
    ts.summary(small(), ["sex"], by="arm").stats(categories="n (ci)")


def test_a_statistic_outside_the_braces():
    with pytest.raises(ts.InputError, match=r"\{sd\}"):
        ts.summary(small(), ["x"], by="arm").stats("{mean:.1f} (sd)")
    ts.summary(small(), ["x"], by="arm").stats("{mean:.1f} (SD {sd:.1f})")


# ---- comparisons


@pytest.mark.parametrize(
    "said", [{"paired": True}, {"ratio": 2}, {"per": 1000}, {"mean": 1}]
)
def test_options_of_the_functions_behind_are_refused(said):
    with pytest.raises(ts.InputError, match=next(iter(said))):
        ts.summary(small(), ["x"], by="arm").compare("A", **said).frame  # noqa: B018
    with pytest.raises(ts.InputError, match=next(iter(said))):
        ts.summary(small(), ["x"], by="arm").p_values(**said).frame  # noqa: B018


def test_scores_of_the_trend_test_are_in_the_note(safety):
    table = safety.counts(read("adae"), flags={"Severe": {"AESEV": "SEVERE"}})
    assert "0, 54, 81" in notes(table.p_values("trend", scores=[0, 54, 81]))


def test_medians_with_strata(cancer):
    table = cancer.summary("AGE").stats("median")
    for said in (None, "median difference (ci)"):
        with pytest.raises(ts.InputError, match=r"medians .* strata="):
            table.compare("Chemotherapy", said, strata=["STAGE"]).frame  # noqa: B018
    both = cancer.summary("AGE").stats(["mean (sd)", "median"])
    assert "edians" in notes(both.compare("Chemotherapy", strata=["STAGE"]))


def test_the_note_names_an_interaction():
    table = ts.summary(small(), ["x"], by="arm").stats("mean (sd)")
    said = notes(table.compare("A", adjust=["z*sex"]))
    assert "z * sex" in said
    assert "*" not in notes(table.compare("A", adjust=["z", "sex"]))


def test_own_label_of_a_comparison():
    table = ts.summary(small(), ["x"], by="arm").stats("mean (sd)")
    with pytest.raises(ts.InputError, match=r"\.texts\("):
        table.compare("A", "Diff: difference (ci)").frame  # noqa: B018


def test_ranks_for_a_flag_name_the_tests_that_fit():
    table = ts.summary(small(), flags={"Woman": {"sex": "F"}}, by="arm")
    with pytest.raises(ts.InputError, match=r"chi-square.*fisher"):
        table.p_values("wilcoxon").frame  # noqa: B018


# ---- precision, N and models


def test_precision_of_a_statistic_that_is_not_there():
    births = read("births")
    model = ts.model(
        births, kind="logistic", event={"low_weight": "yes"}, predictors=["smokes"]
    )
    with pytest.warns(ts.SummaryWarning, match="hazard ratio"):
        model.precision(hazard_ratio=".4f")
    with pytest.warns(ts.SummaryWarning, match="odds ratio"):
        ts.summary(small(), ["x"], by="arm").compare("A").precision(odds_ratio=".3f")


@pytest.mark.filterwarnings("error")
def test_precision_may_come_before_the_step_that_adds_the_number():
    table = ts.summary(small(), ["x"], by="arm").stats("mean (sd)")
    table = table.precision(p=".2f", difference=".3f").compare("A").p_values()
    assert re.search(r"\d\.\d{3} \(", str(table))


@pytest.mark.filterwarnings("error")
def test_precision_that_changes_something_does_not_warn(safety):
    births = read("births")
    ts.model(
        births, kind="logistic", event={"low_weight": "yes"}, predictors=["smokes"]
    ).precision(odds_ratio=".4f", ci=".2f", p=".4f")
    ts.summary(small(), ["x"], by="arm").precision(mean=".2f").compare("A")
    ts.summary(small(), ["x"], by="arm").compare("A").precision(difference=".2f")
    people = ts.subject_data(small().assign(id=range(12)), id="id", by="arm")
    people.precision(sd=".3f").summary(["sex"])


def test_combined_rows_of_n_have_no_text(adsl):
    one = ts.summary(adsl, ["SEX"], by="TRT01A")
    two = ts.summary(adsl, ["SEX"], by="TRT01A", where={"AGE": ">=75"})
    both = ts.combine({"All": one, "75 or older": two})
    with pytest.raises(ts.InputError, match=r"\.texts\("):
        both.show_n("n={n}").frame  # noqa: B018
    both.show_n(False)


def test_p_values_of_an_mmrm_are_in_its_tests(adsl):
    visits = read("adqs").merge(adsl[["USUBJID", "TRT01P"]])
    table = ts.model(
        visits,
        kind="mmrm",
        id="USUBJID",
        value="CHG",
        time="AVISIT",
        where={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
        predictors=["TRT01P*AVISIT", "BASE*AVISIT"],
    )
    with pytest.raises(ts.InputError, match="tests"):
        table.p_values().frame  # noqa: B018


def test_per_as_a_text():
    with pytest.raises(ts.InputError, match="without quotes"):
        ts.model(
            read("births"),
            kind="logistic",
            event={"low_weight": "yes"},
            predictors=["age"],
            per={"age": "10"},
        )


def test_the_first_rows_stay_if_no_term_is_frequent(safety):
    table = safety.counts(
        read("adae"),
        ["AEDECOD"],
        top_rows={"Any adverse event": "any", "Number of events": "events"},
        at_least="99%",
    )
    assert "Any adverse event" in str(table)
    assert "Number of events" in str(table)


def test_the_label_of_a_cell_says_a_word_once(safety):
    table = safety.counts(
        read("adae"), ["AEBODSYS"], time_at_risk="TRTDURD", time_unit="days"
    ).stats(categories=["n (%)", "{event rate:.1f} ({years:.1f} years)"])
    assert "Event rate (years)" in str(table)
    assert "years years" not in str(table)
