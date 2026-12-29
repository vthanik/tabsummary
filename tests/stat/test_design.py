"""The model matrix: what a coefficient, a mean and a type 3 test mean.

The numbers of type 3 tests stand in test_linear.py, against SAS and R.
"""

from __future__ import annotations

import datetime
from itertools import product

import numpy as np
import pandas as pd
import polars as pl
import pytest

from tabular_summary._errors import InputError
from tabular_summary.stat._design import is_missing, make_design, parse_terms
from tabular_summary.stat.count import poisson
from tabular_summary.stat.cox_model import cox
from tabular_summary.stat.linear import linear
from tabular_summary.stat.logistic import logistic
from tabular_summary.stat.mmrm import mmrm


@pytest.mark.parametrize(
    ("predictors", "terms"),
    [
        (["a", "b"], [("a",), ("b",)]),
        (["a*b"], [("a",), ("b",), ("a", "b")]),
        (["a:b"], [("a", "b")]),
        (["a * b", "b", "b*a"], [("a",), ("b",), ("a", "b")]),
        (
            ["a*b*c"],
            [
                ("a",),
                ("b",),
                ("c",),
                ("a", "b"),
                ("a", "c"),
                ("b", "c"),
                ("a", "b", "c"),
            ],
        ),
        ("x:y", [("x:y",)]),
        (["x:y"], [("x:y",)]),
        ([], []),
    ],
)
def test_parse_terms(predictors, terms) -> None:
    assert list(parse_terms(predictors, ["a", "b", "c", "x:y"])) == terms


@pytest.mark.parametrize(
    ("predictor", "words"),
    [("a*b:c", "not both"), ("aa", "'a'"), ("a*a", "twice")],
)
def test_parse_errors(predictor: str, words: str) -> None:
    with pytest.raises(InputError, match=words):
        parse_terms([predictor], ["a", "b", "c"])


def test_names_and_levels_are_kept_apart_whatever_they_hold() -> None:
    d = {"arm: x": ["A*B", "A:B", "A*B", "A:B"], "sex": ["F", "F", "M", "M"]}
    design = make_design(d, ["arm: x", "sex"])
    one, two = design.coefficients()
    assert (one.columns, one.levels, one.references) == (
        ("arm: x",),
        ("A:B",),
        ("A*B",),
    )
    assert (two.columns, two.levels, two.references) == (("sex",), ("M",), ("F",))


def test_the_meaning_of_the_coefficients_of_an_interaction() -> None:
    d = {
        "arm": list("PPQQPPQQ"),
        "sex": list("FMFMFMFM"),
        "age": [1, 2, 3, 5, 8, 13, 21, 34],
    }
    design = make_design(d, ["arm*sex", "arm*age"], per={"age": 10})
    found = {c.columns: c for c in design.coefficients()}
    assert found["arm",].at == (("sex", "F"), ("age", 0))
    assert found["arm", "sex"].differences == 2
    assert found["arm", "sex"].references == ("P", "F")
    assert found["age",].levels == ("per 10",)
    assert found["age",].at == (("arm", "P"),)
    assert found["arm", "age"].levels == ("Q", "per 10")


def test_a_slope_for_each_group_without_a_common_one() -> None:
    d = {"arm": list("PPPQQQ"), "age": [1, 2, 3, 1, 2, 3]}
    fit = linear([1.0, 2.0, 3.0, 5.0, 8.0, 11.0], d, ["arm", "arm:age"])
    slopes = [r for r in fit.estimates if r.columns == ("arm", "age")]
    assert [r.levels[0] for r in slopes] == ["P", "Q"]
    assert [r.references[0] for r in slopes] == [None, None]
    assert [r.estimate for r in slopes] == pytest.approx([1, 3])


def test_levels_are_sorted_as_people_read_them() -> None:
    weeks = ["Week 16", "Week 8", "Baseline", "Week 100"]
    assert make_design({"v": weeks}).levels["v"] == (
        "Baseline",
        "Week 8",
        "Week 16",
        "Week 100",
    )
    given = make_design({"v": weeks}, levels={"v": weeks})
    assert given.levels["v"] == tuple(weeks)
    ordered = pd.Series(pd.Categorical(weeks, categories=weeks[::-1]))
    assert make_design({"v": ordered}).levels["v"] == tuple(weeks[::-1])


def test_a_number_is_a_category_only_if_you_name_it() -> None:
    d = {"site": [701, 702, 703, 701, 702, 703]}
    number = make_design(d)
    assert number.levels == {} and "in reference=" in number.notes[0]
    assert make_design(d, reference={"site": 702}).reference == {"site": 1}
    assert make_design(d, reference={"site": "702"}).reference == {"site": 1}
    assert make_design(d, levels={"site": [703, 702, 701]}).levels["site"][0] == 703
    assert make_design({"yes": [True, False, True]}).levels["yes"] == (False, True)
    dates = [datetime.date(2024, 1, 2), datetime.date(2024, 1, 1)]
    assert make_design({"day": dates}).levels["day"] == tuple(sorted(dates))


@pytest.mark.parametrize("gone", [None, float("nan"), np.nan, pd.NA, pd.NaT, "", "  "])
def test_what_counts_as_missing(gone) -> None:
    assert is_missing(gone)
    assert not is_missing(0) and not is_missing("None") and not is_missing(False)
    design = make_design({"a": ["x", gone, "y"], "b": [1, 2, 3.5]})
    assert list(design.used) == [True, False, True]


def test_every_kind_of_table() -> None:
    d = {"a": ["x", "y", None, "x"], "b": [1, 2, 3, 4]}
    want = make_design(d).full
    for table in (pd.DataFrame(d), pl.DataFrame(d)):
        assert np.array_equal(make_design(table).full, want)
    with pytest.raises(InputError, match="by name"):
        make_design([1, 2, 3])


def test_a_mean_of_equal_and_of_observed_weights() -> None:
    d = {"arm": list("PPPQ"), "sex": list("FFMM")}
    design = make_design(d, ["arm*sex"])
    # Columns: 1, arm P Q, sex F M, then PF PM QF QM.
    assert list(design.mean({"arm": 0})) == [1, 1, 0, 0.5, 0.5, 0.5, 0.5, 0, 0]
    assert list(design.mean({"arm": 1}, "observed")) == [
        1,
        0,
        1,
        0.5,
        0.5,
        0,
        0,
        0.5,
        0.5,
    ]
    assert list(design.mean({"arm": 1, "sex": 0})) == [1, 0, 1, 1, 0, 0, 0, 1, 0]
    # Nobody is in cell Q F, so a mean over it is not estimable.
    assert design.to_basis(design.mean({"arm": 1})) is None
    assert design.to_basis(design.mean({"arm": 0})) is not None
    assert "arm 'Q' and sex 'F'" in " ".join(design.notes)


def test_type_3_of_a_table_with_equal_cells_is_the_plain_analysis() -> None:
    rng = np.random.default_rng(2)
    cells = [c for c in product("PQR", "FM", "ab") for _ in range(4)]
    d = {k: [c[i] for c in cells] for i, k in enumerate(("arm", "sex", "site"))}
    y = rng.normal(size=48)
    fit = linear(y, d, ["arm*sex*site"])
    table = pd.DataFrame(d).assign(y=y)
    mse = fit.more["residual_sd"] ** 2
    for name in ("arm", "sex", "site"):
        g = table.groupby(name).y
        between = (g.size() * (g.mean() - y.mean()) ** 2).sum()
        test = next(t for t in fit.tests if t.column == name)
        assert test.statistic == pytest.approx(between / test.df / mse)


def test_type_3_does_not_depend_on_the_reference_or_the_order_of_terms() -> None:
    rng = np.random.default_rng(3)
    n = 80
    d = {
        "arm": list(rng.choice(list("PQR"), n)),
        "sex": list(rng.choice(["F", "M"], n)),
        "age": list(rng.normal(60, 9, n)),
    }
    y = rng.normal(size=n)
    a = linear(y, d, ["arm*sex*age"])
    b = linear(y, d, ["age*sex*arm"], reference={"arm": "Q", "sex": "M"})
    one = {frozenset(t.column.split("*")): t.statistic for t in a.tests}
    two = {frozenset(t.column.split("*")): t.statistic for t in b.tests}
    assert len(one) == 7
    assert one == pytest.approx(two, rel=1e-7)


def test_predictors_that_say_the_same_are_named() -> None:
    d = {"arm": list("PPQQPQ"), "dose": [0, 0, 50, 50, 0, 50], "x": [1, 5, 2, 4, 3, 7]}
    design = make_design(d, ["arm", "dose", "x"])
    (note,) = design.overlap_notes()
    assert "arm" in note and "dose" in note and "x" not in note.split(".")[0]
    assert make_design(d, ["arm", "x"]).overlap_notes() == []


def test_a_number_beyond_what_it_can_be() -> None:
    with pytest.raises(InputError, match="not finite"):
        make_design({"x": [1.0, float("inf")]})
    with pytest.raises(InputError, match="per= is for numbers"):
        make_design({"arm": list("PQ")}, per={"arm": 10})
    with pytest.raises(InputError, match="has no complete row"):
        make_design({"a": ["x", "y"], "b": [None, 1]}, reference={"a": "x"})
    with pytest.raises(InputError, match="b has 1 values"):
        make_design({"a": [1, 2], "b": [1]})


def test_every_model_takes_a_data_frame() -> None:
    d = {
        "id": [1, 1, 2, 2, 3, 3, 4, 4],
        "week": [1, 2] * 4,
        "arm": list("PPQQPPQQ"),
        "y": [1, 0, 2, 3, 0, 1, 4, 2],
        "e": [1, 0, 0, 1, 1, 1, 1, 0],
    }
    for make in (pd.DataFrame, pl.DataFrame):
        t = make(d)
        fits = [
            linear(t["y"], t, ["arm"], id="id"),
            logistic(t["e"], t, ["arm"], id="id"),
            poisson(t["y"], t, ["arm"], id="id"),
            cox(t["y"], t["e"], t, ["arm"], strata="week", id="id"),
            mmrm(t["y"], t, ["arm*week"], id="id", time="week"),
        ]
        assert [f.fit.subjects for f in fits] == [4] * 5
