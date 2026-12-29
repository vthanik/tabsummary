"""``.compare()`` and ``.p_values()`` against R, SAS and hand-made cases."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from reference import (
    ADAS,
    ARMS,
    HOME,
    LUNG,
    SEX,
    VISITS,
    check,
    expected,
    line,
    same,
    text,
)

import tabular_summary as ts

GOOD = {"Good": {"good": 1}}
SHARES = LUNG.assign(good=(LUNG["ecog"] <= 1).astype(int))
EFFECT = ("estimate", "conf_low", "conf_high")


def numbers(data: Any = LUNG, **options: Any) -> ts.Result:
    said = {"by": "sex", "levels": SEX} | options
    return ts.summary(data, {"time": "Time"}, **said).stats("mean (sd)")


def shares() -> ts.Result:
    return ts.summary(SHARES, flags=GOOD, by="sex", levels=SEX)


def adas(rows: str = "change", **options: Any) -> ts.Result:
    said = {"by": "arm", "levels": {"arm": ARMS}} | options
    return ts.summary(ADAS, rows, **said).stats({"change": "mean (sd)"})


# ---- strata and models, against R ----


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_shares_in_strata(engine: str) -> None:
    data = SHARES if engine == "pandas" else pl.from_pandas(SHARES)
    table = (
        ts.summary(data, flags=GOOD, by="sex", levels=SEX)
        .compare("Men", ["difference (ci)", "odds ratio (ci)"], strata="part")
        .p_values("chi-square")
    )
    found = table.tables["comparisons"]
    if engine == "polars":
        found = pd.DataFrame(found.to_dict(as_series=False))
    difference = line(found, measure="difference")
    for name, want in expected("tables", "difference strata").items():
        same(difference[name], want, name)
    check(line(found, measure="odds ratio"), "tables", "odds ratio strata", *EFFECT)
    tests = table.tables["tests"]
    p = tests["p_value"].to_list() if engine == "polars" else tests["p_value"].tolist()
    same(p[0], expected("tables", "cmh")["p_value"], "cmh")


def test_subjects_without_a_stratum_are_told() -> None:
    data = SHARES.assign(part=SHARES["part"].where(SHARES.index > 2))
    base = ts.summary(data, flags=GOOD, by="sex", levels=SEX)
    table = base.compare("Men", strata="part").p_values()
    told = [n for n in table._board.notes if "stratum" in n]
    assert told == ["Excluded from the comparison: 3 subjects with a missing stratum."]
    ranks = numbers(data).p_values("wilcoxon", strata="part")
    assert (
        "Excluded from the comparison: 3 rows with a missing "
        "stratum." in ranks._board.notes
    )


def test_shares_in_a_logistic_model() -> None:
    table = shares().compare("Men", "odds ratio (ci)", adjust=["age"]).p_values()
    row = line(table.tables["comparisons"])
    check(row, "tables", "odds ratio adjust", *EFFECT, "p_value")


@pytest.mark.parametrize(
    ("test", "options"),
    [("ancova lung", {"adjust": ["age"]}), ("strata lung", {"strata": ["part"]})],
)
def test_adjusted_means(test: str, options: dict[str, Any]) -> None:
    table = numbers().compare("Men", **options).p_values()
    check(line(table.tables["comparisons"]), "tables", test, *EFFECT, "p_value")
    means = table.tables["adjusted means"]
    for group in SEX["sex"]:
        row = line(means, level=group)
        want = expected("tables", test)
        same(row["estimate"], want[f"mean {group}"], group)
        same(row["std_error"], want[f"se {group}"], group)


def test_the_note_of_a_mean_ratio_names_its_interval() -> None:
    table = numbers().stats("geometric mean").compare("Men", "mean ratio (ci)")
    assert any("t interval on the log scale." in n for n in table.notes)
    assert not any("t on the log" in n for n in table.notes)


def test_a_mean_ratio_from_a_model() -> None:
    means = numbers().stats("geometric mean")
    table = means.compare("Men", "mean ratio (ci)", adjust=["age"]).p_values()
    row = line(table.tables["comparisons"])
    check(row, "tables", "mean ratio adjust", *EFFECT, "p_value")


def test_van_elteren() -> None:
    table = numbers().p_values("wilcoxon", strata="part")
    check(line(table.tables["tests"]), "tables", "van elteren", "p_value")


# ---- the printed tables of SAS ----


def test_ancova_of_the_pilot_study() -> None:
    table = (
        adas()
        .compare("Placebo", strata=["site"], adjust=["base"], weights="observed")
        .p_values()
    )
    want = expected("models_sas", "adas")
    for group in ("Low", "High"):
        row = line(table.tables["comparisons"], group=group)
        same(row["estimate"], want[f"{group} Placebo"], group)
        for name in ("std_error", "conf_low", "conf_high", "p_value"):
            same(row[name], want[f"{group} Placebo {name}"], f"{group} {name}")
    for group in ARMS:
        row = line(table.tables["adjusted means"], level=group)
        same(row["estimate"], want[f"mean {group}"], group)


def test_the_mean_has_its_name_above_an_adjusted_mean() -> None:
    """Two rows of numbers below a visit, so each one says what it is."""
    plain = ts.over_time(
        VISITS, {"change": "Change"}, time="visit", by="arm", id="id",
        levels={"arm": ARMS},
    ).stats("mean (sd)")  # fmt: skip
    assert plain._board.stub.startswith("Change, mean (SD)")
    board = plain.compare("Placebo", adjust=["base"])._board
    assert board.stub == "Change\n  visit"
    head, mean, adjusted = [(r.label, r.indent, r.kind) for r in board.rows[:3]]
    assert head[1:] == (0, "heading")
    assert mean == ("Mean (SD)", 1, "value")
    assert adjusted == ("Adjusted mean (SE)", 1, "value")
    assert {r.label for r in board.rows if r.kind == "value"} == {mean[0], adjusted[0]}


def test_cibic_in_the_sites_is_the_printed_p_value() -> None:
    levels = {"arm": ARMS, "cibic": sorted(ADAS["cibic"].dropna().unique())}
    table = ts.summary(ADAS, "cibic", by="arm", levels=levels)
    found = table.p_values("row means", strata="site").tables["tests"]
    assert round(line(found)["p_value"], 4) == 0.6180


def mixed(**options: Any) -> ts.Result:
    return (
        ts.over_time(
            VISITS, "change", time="visit", by="arm", id="id", levels={"arm": ARMS}
        )
        .compare(
            "Placebo", strata=["site"], adjust=["base*visit"], method=ts.mmrm(**options)
        )
        .p_values()
    )


def test_mmrm_is_that_of_r_and_sas() -> None:
    table = mixed()
    want = expected("models_r", "mmrm unstructured")
    rows = table.tables["comparisons"]
    names = ("estimate", "std_error", "df", "conf_low", "conf_high")
    compared = 0
    for group in ("Low", "High"):
        for visit in (8, 16, 24):
            row = line(rows, group=group, within=f"visit = {visit}")
            for name in names:
                same(row[name], want[f"{group} - Placebo {visit} {name}"], name)
                compared += 1
    assert compared == 30
    over = line(table.tables["differences"], visit="over all visits", level="High")
    same(over["estimate"], want["High - Placebo estimate"], "over all visits")
    assert {*table.tables["differences"]["within"]} == {""}
    printed = expected("models_sas", "mmrm")
    for group in ARMS:
        row = line(table.tables["adjusted means"], visit="over all visits", level=group)
        for name in ("std_error", "df"):
            same(row[name], printed[f"mean {group} {name}"], f"{group} {name}")
    assert abs(table.tables["model fit"]["aic"].iloc[0] - printed["aic"][0]) < 0.06


# ---- several comparisons and corrected p-values ----


def p_of(table: ts.Result, column: str = "p_value") -> list[float]:
    return [float(p) for p in table.tables["tests"][column]]


def test_corrected_p_values_by_hand() -> None:
    base = adas().compare("Placebo")
    low, high = p_of(base.p_values())
    small, large = sorted([low, high])
    corrected = base.p_values(correct_for="bonferroni", family="groups")
    assert p_of(corrected, "p_corrected") == pytest.approx(
        [min(1, 2 * low), min(1, 2 * high)]
    )
    assert corrected.cell("change, mean (SD)", corrected._board.columns[-1].key) == (
        "0.384"
    )
    step = base.p_values(correct_for="holm", family="groups")
    first = min(1, 2 * small)
    holm = sorted(p_of(step, "p_corrected"))
    assert holm == pytest.approx([first, max(first, large)])
    assert any("(Holm)" in note for note in step.notes)


def test_dunnett_and_tukey_lie_between_nothing_and_bonferroni() -> None:
    base = adas().compare("Placebo")
    dunnett = base.p_values(correct_for="dunnett")
    tukey = adas().compare("all pairs").p_values(correct_for="tukey")
    for table, many in ((dunnett, 2), (tukey, 3)):
        plain, corrected = p_of(table), p_of(table, "p_corrected")
        assert len(corrected) == many
        for one, more in zip(plain, corrected, strict=True):
            assert one < more < min(1, many * one) + 0.02
    with pytest.raises(ts.InputError, match="compares all groups with one"):
        adas().compare("all pairs").p_values(correct_for="dunnett")


def corrected(table: ts.Result) -> dict[str, float]:
    """The corrected p-values, by the two groups."""
    found = table.tables["tests"]
    names = zip(found["group"], found["reference"], strict=True)
    return {
        f"{a} {b}": float(p)
        for (a, b), p in zip(names, found["p_corrected"], strict=True)
    }


ADJUSTED = [
    ("arm base", {"adjust": ["base"]}),
    ("arm", {"adjust": ["base"], "strata": "site"}),
]


@pytest.mark.parametrize("engine", ["pandas", "polars"])
@pytest.mark.parametrize(("name", "how"), ADJUSTED, ids=["covariate", "strata"])
def test_dunnett_and_tukey_of_adjusted_means(
    name: str, how: dict[str, Any], engine: str
) -> None:
    data = ADAS if engine == "pandas" else pl.from_pandas(ADAS)
    base = ts.summary(data, "change", by="arm", levels={"arm": ARMS}).stats("mean (sd)")
    table = base.compare("Placebo", **how).p_values(correct_for="dunnett")
    found = corrected(table)
    assert len(found) == 2
    for group, want in expected("fuller", f"{name} dunnett").items():
        same(found[f"{group} Placebo"], want, group)
    found = corrected(base.compare("all pairs", **how).p_values(correct_for="tukey"))
    assert len(found) == 3
    for pair, want in expected("fuller", f"{name} tukey").items():
        same(found[pair], want, pair)
    # Before the correction it is the test of the model, and the notes name both
    plain = base.compare("Placebo", **how).p_values()
    assert p_of(table) == p_of(plain)
    assert any(n.startswith("p-value: analysis of covariance") for n in table.notes)
    assert any("multiple comparisons of the groups (Dunnett)" in n for n in table.notes)


def test_tukey_of_adjusted_means_against_the_sas_run() -> None:
    """PROC GLM, ``lsmeans drug / pdiff=all adjust=tukey``, in our run of SAS."""
    run = pd.read_csv(HOME / "sas/sas_run.csv", header=None, usecols=[0, 1, 2])
    data = pd.read_csv(HOME / "data/models_two_way.csv").dropna()
    data = data.assign(
        drug=data["drug"].astype(str), disease=data["disease"].astype(str)
    )
    base = ts.summary(data, "y", by="drug").stats("mean (sd)")
    table = base.compare("all pairs", adjust=["disease", "drug*disease"])
    found = corrected(table.p_values(correct_for="tukey"))
    want = run[(run[0] == "glm_two_way") & run[1].str.endswith("p Tukey")]
    assert len(want) == len(found) == 6
    for name, p in zip(want[1], want[2], strict=True):
        _, one, _, other, *_ = name.split()
        assert found[f"{other} {one}"] == pytest.approx(float(p), abs=1e-9)


def test_dunnett_of_five_groups_against_one() -> None:
    sites = ["701", "704", "708", "710", "716", "900"]
    data = ADAS.assign(site=ADAS["site"].astype(str))
    data = data[data["site"].isin(sites)]

    def make() -> dict[str, float]:
        table = ts.summary(data, "change", by="site", levels={"site": sites})
        table = table.stats("mean (sd)").compare("701", adjust=["base", "arm"])
        return corrected(table.p_values(correct_for="dunnett"))

    found = make()
    assert len(found) == 5
    for group, want in expected("fuller", "six sites dunnett").items():
        same(found[f"{group} 701"], want, group)
    assert make() == found  # to the last digit: no random numbers


def test_strata_alone_are_a_model_too() -> None:
    table = adas().compare("Placebo", strata="site").p_values(correct_for="dunnett")
    plain = p_of(table)
    for one, more in zip(plain, corrected(table).values(), strict=True):
        assert one < more < min(1, 2 * one) + 0.02


@pytest.mark.parametrize("how", [{}, {"adjust": ["base"]}, {"strata": "site"}])
@pytest.mark.parametrize("word", ["dunnett", "tukey"])
def test_the_ratio_of_geometric_means_is_corrected_on_logs(
    how: dict[str, Any], word: str
) -> None:
    data = ADAS.assign(size=np.exp(ADAS["change"] / 20))
    whom = "Placebo" if word == "dunnett" else "all pairs"

    def make(column: str, shown: str, effect: str) -> dict[str, float]:
        base = ts.summary(data, column, by="arm", levels={"arm": ARMS}).stats(shown)
        table = base.compare(whom, effect, **how).p_values(correct_for=word)
        return corrected(table)

    want = make("change", "mean (sd)", "difference (ci)")
    found = make("size", "geometric mean", "mean ratio (ci)")
    assert found == pytest.approx(want, rel=1e-7)


def test_a_group_without_values_is_not_counted() -> None:
    data = ADAS.assign(change=ADAS["change"].where(ADAS["arm"] != "Low"))
    base = ts.summary(data, "change", by="arm", levels={"arm": ARMS}).stats("mean (sd)")
    table = base.compare("Placebo", adjust=["base"]).p_values(correct_for="dunnett")
    tests = table.tables["tests"]
    assert np.isnan(tests["p_corrected"][0])
    assert tests["p_corrected"][1] == pytest.approx(tests["p_value"][1])
    table = base.compare("all pairs", adjust=["base"]).p_values(correct_for="tukey")
    row = line(table.tables["tests"], group="High", reference="Placebo")
    assert row["p_corrected"] == pytest.approx(row["p_value"])
    # and nothing can be compared with a group without values
    data = ADAS.assign(change=ADAS["change"].where(ADAS["arm"] != "Placebo"))
    base = ts.summary(data, "change", by="arm", levels={"arm": ARMS}).stats("mean (sd)")
    table = base.compare("Placebo", adjust=["base"]).p_values(correct_for="dunnett")
    assert np.isnan(p_of(table, "p_corrected")).all()


POOLED = {"pool": {"Any": ["Low", "High"]}}
NOT_OF_MEANS = [
    ("wilcoxon", lambda: adas().compare("Placebo"), {"tests": "wilcoxon"}),
    ("own test", lambda: adas().compare("Placebo"), {"tests": lambda v: 0.5}),
    (
        "van Elteren",
        lambda: adas().compare("Placebo", strata="site"),
        {"tests": "wilcoxon"},
    ),
    (
        "median",
        lambda: (
            ts.summary(ADAS, "change", by="arm", levels={"arm": ARMS})
            .stats("median")
            .compare("Placebo")
        ),
        {},
    ),
    (
        "mmrm",
        lambda: (
            ts.over_time(
                VISITS, "change", time="visit", id="id", by="arm", levels={"arm": ARMS}
            )
            .stats("mean")
            .compare("Placebo", adjust=["base"], method=ts.mmrm())
        ),
        {},
    ),
]


@pytest.mark.parametrize("word", ["dunnett", "tukey"])
@pytest.mark.parametrize(
    ("make", "said"), [x[1:] for x in NOT_OF_MEANS], ids=[x[0] for x in NOT_OF_MEANS]
)
def test_only_tests_of_means_get_dunnett_or_tukey(
    make: Any, said: dict[str, Any], word: str
) -> None:
    """Each did print the p-value of a test of means under the name of another."""
    test = {"tests": said["tests"]} if said else {}
    with pytest.raises(ts.InputError, match=r'is for means.*correct_for="holm"'):
        _ = make().p_values(*test.values(), correct_for=word).tables


@pytest.mark.parametrize("how", [{}, {"adjust": ["base"]}])
def test_groups_that_share_subjects_get_no_dunnett(how: dict[str, Any]) -> None:
    with pytest.raises(ts.InputError, match="'Low' and 'Any' share subjects"):
        table = adas(**POOLED).compare("Placebo", **how)
        _ = table.p_values(correct_for="dunnett").tables


def test_dunnett_needs_one_model_for_all_groups() -> None:
    table = adas().compare("Placebo", adjust=["base"], use="compared groups")
    with pytest.raises(ts.InputError, match=r'one model.*use="all groups"'):
        _ = table.p_values(correct_for="dunnett").tables


def test_all_pairs() -> None:
    found = adas().compare("all pairs").tables["comparisons"]
    pairs = list(zip(found["group"], found["reference"], strict=True))
    assert pairs == [("Low", "Placebo"), ("High", "Placebo"), ("High", "Low")]


def test_columns_that_want_one_key_get_a_number() -> None:
    """The search for a free name must end: once it filled the memory."""
    table = numbers().compare("Men", strata="part").compare("Men", strata="part")
    keys = [c.key for c in table._board.columns if c.role == "effect"]
    assert len(keys) == 2
    assert keys[1] == f"{keys[0]} 2"


def test_p_values_below_stand_under_their_group() -> None:
    table = numbers().compare("Men", place="below").p_values()
    rows = {row[0].strip(): row[1:] for row in text(table)}
    assert rows["p-value"][0] == ""
    assert rows["p-value"][1] != ""


def test_notes_name_the_method_and_the_row() -> None:
    table = ts.summary(LUNG, {"age": "Age (years)", "ecog": "ECOG"}, by="sex",
                       levels=SEX | {"ecog": [0, 1, 2, 3]}).p_values()  # fmt: skip
    said = [note for note in table.notes if note.startswith("p-value: ")]
    assert len(said) == 2
    assert said[0].endswith("for Age (years).")
    assert said[1].endswith("for ECOG.")


def test_two_headings_compare_inside_the_other_one() -> None:
    table = numbers(by=["old", "sex"]).compare("Men")
    found = table.tables["comparisons"]
    assert len(found) == 2
    for group, old in (("Yes | Women", True), ("No | Women", False)):
        means = LUNG[LUNG["old"] == old].groupby("sex")["time"].mean()
        row = line(found, group=group)
        assert row["estimate"] == pytest.approx(means[2] - means[1])


def test_joined_groups_are_compared_with_their_own_members_never() -> None:
    table = adas(pool={"Active": ["Low", "High"]}).compare("Placebo")
    assert {*table.tables["comparisons"]["group"]} == {"Low", "High", "Active"}
    with pytest.raises(ts.InputError, match="same subjects are in both"):
        adas(levels={"arm": ["Low", "High"]}, pool={"All": ["Low", "High"]}).compare(
            "All"
        )


# ---- cases at the edge ----


def tiny(**columns: list[Any]) -> pd.DataFrame:
    return pd.DataFrame(columns)


@pytest.mark.parametrize("value", [0, 1])
def test_nobody_or_everybody_has_it(value: int) -> None:
    data = tiny(g=list("AAABBBC"), y=[value] * 6 + [1 - value])
    levels = {"g": ["A", "B"]}
    table = (
        ts.summary(data, flags={"Yes": {"y": 1}}, by="g", levels=levels)
        .compare("A", ["difference (ci)", "odds ratio (ci)"])
        .p_values("chi-square")
    )
    found = table.tables["comparisons"]
    assert line(found, measure="difference")["estimate"] == 0
    assert np.isnan(line(found, measure="odds ratio")["estimate"])
    assert "NE, not estimable" in table.notes[-1]


def test_all_values_are_equal() -> None:
    data = tiny(g=list("AAABBB"), y=[2.0] * 6)
    table = ts.summary(data, "y", by="g").stats("mean (sd)").compare("A").p_values()
    assert text(table)[-1][-1] == "NE"
    assert "NE, not estimable" in table.notes[-1]


def test_one_subject_in_a_group_and_an_empty_group() -> None:
    data = tiny(g=list("AAAB"), y=[1.0, 2.0, 4.0, 3.0])
    table = (
        ts.summary(data, "y", by="g", levels={"g": ["A", "B", "C"]})
        .stats("mean (sd)")
        .compare("A")
        .p_values()
    )
    found = table.tables["comparisons"]
    assert {*found["group"]} <= {"B", "C"}
    assert found["p_value"].isna().all()


def test_ties_only() -> None:
    data = tiny(g=list("AABB"), y=[1.0, 1.0, 1.0, 1.0])
    table = ts.summary(data, "y", by="g").p_values("wilcoxon")
    p = line(table.tables["tests"])["p_value"]
    assert np.isnan(p) or p == 1


# ---- mistakes ----


@pytest.mark.parametrize(
    ("said", "message"),
    [
        (lambda: numbers().compare("Man"), "Men"),
        (
            lambda: numbers().compare("Men", "odds ratio (ci)"),
            "does not fit this table",
        ),
        (lambda: numbers().compare("Men", "mean ratio (ci)"), "stats.'geometric mean'"),
        (lambda: numbers().compare("Men", "nonsense"), "names no comparison"),
        (lambda: numbers().compare("Men", strata="nope"), "nope"),
        (
            lambda: numbers().compare("Men", strata="part", adjust="part"),
            "in strata= and in adjust=",
        ),
        (lambda: numbers().compare("Men", confidence=95), "between 0 and 1"),
        (lambda: numbers().compare("Men", ties="breslow"), "this comparison.$"),
        (lambda: numbers().p_values("log-rank"), "does not fit"),
        (lambda: numbers().p_values("magic"), "there is no test 'magic'"),
        (
            lambda: numbers().compare("Men").p_values(correct_for="holm"),
            "say which p-values belong together",
        ),
        (
            lambda: numbers().compare("Men").p_values(family="rows"),
            "needs correct_for=",
        ),
        (
            lambda: shares().compare("Men", "risk ratio (ci)", adjust=["age"]),
            "adjust= gives an odds ratio",
        ),
        (
            lambda: numbers().compare("Men", method=ts.mmrm()),
            "Start with ts.over_time",
        ),
        (lambda: ts.summary(LUNG, "time").compare("Men"), "Name them with by="),
    ],
)
def test_mistakes(said: Any, message: str) -> None:
    with pytest.raises(ts.InputError, match=message):
        _ = said().tables


def test_dashes_are_plain() -> None:
    table = numbers().compare("Men", adjust=["age"]).p_values()
    words = " ".join([*table.notes, *(c.label for c in table._board.columns)])
    assert not {"\u2013", "\u2014"} & {*words}


def test_a_number_that_may_be_a_category() -> None:
    data = LUNG.assign(site=np.resize([701, 702, 703], len(LUNG)))
    note = (
        "site has only 3 distinct values and is used as a number. "
        "Name it in levels= to make it a category."
    )
    table = numbers(data).compare("Men", adjust=["site"])
    assert note in table._board.notes
    levels = SEX | {"site": [701, 702, 703]}
    named = numbers(data, levels=levels).compare("Men", adjust=["site"])
    assert note not in named._board.notes


# ---- the p-value of a ratio of means belongs to its interval ----


def _doses() -> pd.DataFrame:
    groups = {"A": [1.0, 2, 4, 9, 30], "B": [3.0, 8, 9, 20, 90], "C": [2.0, 7, 7, 40]}
    return pd.DataFrame([(g, v) for g, own in groups.items() for v in own]).set_axis(
        ["group", "level"], axis=1
    )


def _p_of(table: ts.Result) -> list[float]:
    own = table.numbers.query("statistic == 'p'")["value"]
    return [float(p) for p in own.dropna()]


@pytest.mark.parametrize(
    "cell", ["geometric mean", ["mean", "geometric mean"], ["geometric mean", "median"]]
)
def test_p_value_of_a_mean_ratio_is_the_one_of_its_interval(cell: Any) -> None:
    data = _doses().query("group != 'C'")
    x, y = (data.loc[data["group"] == g, "level"] for g in "BA")
    table = ts.summary(data, "level", by="group").stats(cell)
    table = table.compare("A", "mean ratio (ci)").p_values()
    want = ts.stat.geometric_mean_ratio(x, y).p_value
    assert abs(want - ts.stat.t_test(x, y).p_value) > 0.05  # the plain test is another
    assert _p_of(table)[-1] == pytest.approx(want, abs=1e-12)
    assert "p-value: Welch t test on the log scale." in table.notes


def test_a_table_of_geometric_means_alone_tests_logarithms() -> None:
    data = _doses()
    table = ts.summary(data, "level", by="group").stats("geometric mean").p_values()
    logs = [np.log(own["level"]) for _, own in data.groupby("group")]
    assert _p_of(table)[-1] == pytest.approx(ts.stat.anova(logs).p_value, abs=1e-12)
    assert "p-value: analysis of variance on the log scale." in table.notes
    named = ts.summary(data, "level", by="group").stats("geometric mean")
    plain = ts.stat.anova([own["level"] for _, own in data.groupby("group")])
    assert _p_of(named.p_values("anova"))[-1] == pytest.approx(plain.p_value)
    zero = data.assign(level=data["level"].where(data["level"] > 1, 0))
    empty = ts.summary(zero, "level", by="group").stats("geometric mean").p_values()
    assert _p_of(empty) == []


def test_two_measures_keep_the_test_of_the_plain_values() -> None:
    data = _doses().query("group != 'C'")
    x, y = (data.loc[data["group"] == g, "level"] for g in "BA")
    table = ts.summary(data, "level", by="group").stats(["mean", "geometric mean"])
    table = table.compare("A", ["difference (ci)", "mean ratio (ci)"]).p_values()
    assert _p_of(table)[-1] == pytest.approx(ts.stat.t_test(x, y).p_value, abs=1e-12)


def test_dunnett_with_two_headings_names_the_reason():
    data = pd.DataFrame({
        "arm": ["A", "B", "C"] * 8, "sex": ["F"] * 12 + ["M"] * 12,
        "x": [float(i * i % 7) for i in range(24)],
    })  # fmt: skip
    table = ts.summary(data, ["x"], by=["sex", "arm"]).compare("A")
    with pytest.raises(ts.InputError, match="one column in by="):
        table.p_values(correct_for="dunnett").numbers  # noqa: B018


def test_all_pairs_list_each_test_of_the_model_once() -> None:
    # Each pair fits the model with its own reference, so the last digits differ.
    r = np.random.default_rng(1)
    data = pd.DataFrame(
        {
            "id": range(240),
            "arm": np.tile(["A", "B", "C"], 80),
            "base": r.normal(20, 4, 240),
            "site": r.choice(list("abcdefghij"), 240),
            "visit": np.repeat([1, 2, 3, 4], 60),
            "change": r.normal(0, 5, 240),
        }
    )
    table = ts.over_time(data, "change", time="visit", by="arm", id="id").compare(
        "all pairs", adjust=["base", "site"]
    )
    tests = table.tables["model tests"]
    assert not tests.duplicated(["within", "term_column"]).any()
    assert len(tests) == 4 * 3
    assert len(table.tables["model fit"]) == 4
