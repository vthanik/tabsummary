"""``reference=["Placebo", "5 mg"]``: two treatments to compare with.

The results are those of one step for each reference. Holm is worked out by hand.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import pytest
from table_data import only_page, stops

import tabsummary as ts

rng = np.random.default_rng(3)
N = 25
ARMS = ["Placebo", "5 mg", "10 mg"]
PEOPLE = pd.DataFrame({
    "id": range(3 * N), "arm": np.repeat(ARMS, N),
    "base": rng.normal(50, 10, 3 * N).round(1),
    "sex": np.tile(["F", "M"], 38)[:75],
})  # fmt: skip
DOSE = PEOPLE["arm"].map({"Placebo": 0, "5 mg": 3, "10 mg": 6})
PEOPLE["score"] = (PEOPLE["base"] * 0.5 + DOSE + rng.normal(0, 5, 3 * N)).round(1)
PEOPLE["days"] = rng.exponential(100 + 20 * DOSE).round() + 1
PEOPLE["event"] = (rng.random(3 * N) < 0.8).astype(int)
TWO = ["Placebo", "5 mg"]


def people(**words: Any) -> Any:
    levels = {"arm": ARMS}
    return ts.subject_data(PEOPLE, id="id", by="arm", levels=levels).table(**words)


def means(**words: Any) -> Any:
    return people(**words).add_summary("score", stats="mean")


def flat(page: Any) -> list[str]:
    return [" ".join(" ".join(c).split()) for c in page.columns]


def compared(table: Any) -> dict[tuple[str, str, str], float]:
    found = table.numbers
    found = found[found["versus"] != ""]
    keys = zip(found["group"], found["versus"], found["statistic"], strict=True)
    return dict(zip(keys, found["value"], strict=True))


def test_each_pair_once_and_each_column_names_its_reference() -> None:
    made = means().add_comparison("difference (ci)", "p-value", reference=TWO)
    assert flat(only_page(made))[-6:] == [
        "5 mg minus Placebo (95% CI)", "5 mg against Placebo p-value",
        "10 mg minus Placebo (95% CI)", "10 mg against Placebo p-value",
        "10 mg minus 5 mg (95% CI)", "10 mg against 5 mg p-value",
    ]  # fmt: skip


@pytest.mark.parametrize("covariates", [None, "base"])
def test_the_numbers_of_one_step_for_each_reference(covariates: Any) -> None:
    words: dict[str, Any] = {"covariates": covariates}
    both = compared(means().add_comparison("difference (ci)", "p-value", reference=TWO,
                                           **words))  # fmt: skip
    alone: dict[Any, float] = {}
    for to, groups in (("Placebo", None), ("5 mg", "10 mg")):
        alone |= compared(
            means().add_comparison(
                "difference (ci)", "p-value", reference=to, groups=groups, **words
            )
        )
    assert both == pytest.approx(alone)
    assert {key[:2] for key in both} == {
        ("5 mg", "Placebo"), ("10 mg", "Placebo"), ("10 mg", "5 mg")
    }  # fmt: skip


def test_the_first_reference_decides_the_direction() -> None:
    made = means().add_comparison("difference (ci)", reference=["5 mg", "Placebo"])
    assert flat(only_page(made))[-3:] == [
        "Placebo minus 5 mg (95% CI)", "10 mg minus 5 mg (95% CI)",
        "10 mg minus Placebo (95% CI)",
    ]  # fmt: skip


def test_only_the_groups_that_are_named() -> None:
    made = means().add_comparison("difference (ci)", reference=TWO, groups="10 mg")
    assert flat(only_page(made))[-2:] == [
        "10 mg minus Placebo (95% CI)", "10 mg minus 5 mg (95% CI)"
    ]  # fmt: skip


def test_a_reference_can_be_among_the_named_groups() -> None:
    """The order of ``reference=`` does not decide if treatments can be compared."""
    for to in (TWO, TWO[::-1]):
        made = means().add_comparison("difference (ci)", reference=to, groups="5 mg")
        assert "5 mg minus Placebo (95% CI)" in flat(only_page(made))[-1]


def test_times_to_an_event_have_a_block_for_each_reference() -> None:
    made = people().add_survival(
        time="days", event={"event": 1}, stats="median", time_unit="days"
    )
    made = made.add_comparison("hazard ratio (ci)", "p-value", reference=TWO)
    rows = only_page(made).rows
    at = [i for i, line in enumerate(rows) if "Compared with" in str(line)]
    assert len(at) == 2
    assert "Placebo" in str(rows[at[0]])
    assert "5 mg" in str(rows[at[1]])
    shown = [[bool(cell) for cell in rows[i + k][1]] for i in at for k in (1, 2)]
    assert shown == [[False, True, True]] * 2 + [[False, False, True]] * 2


def test_no_correction_without_the_word() -> None:
    """Holm over the three pairs: the smallest times 3, the next times 2."""
    plain = means().add_comparison("p-value", reference=TWO)
    assert not [n for n in only_page(plain).notes if "adjusted for" in n]
    holm = means().add_comparison("p-value", reference=TWO, p_adjust="holm")
    p = sorted(compared(plain).values())
    want = np.minimum(np.maximum.accumulate([3 * p[0], 2 * p[1], p[2]]), 1)
    assert sorted(compared(holm).values()) == pytest.approx(want)
    assert any("3 comparisons in each row" in n for n in only_page(holm).notes)
    one = means().add_comparison(
        "p-value", reference=TWO, groups="10 mg", p_adjust="holm"
    )
    assert any("2 comparisons in each row" in n for n in only_page(one).notes)


def test_the_interaction_of_each_pair() -> None:
    made = means(subgroups="sex").add_comparison(
        "difference (ci)", "interaction p-value", reference=TWO
    )
    found = [h for h in flat(only_page(made)) if "Interaction" in h]
    assert found == [
        "5 mg against Placebo Interaction p-value",
        "10 mg against Placebo Interaction p-value",
        "10 mg against 5 mg Interaction p-value",
    ]


def test_a_forest_plot_has_a_panel_for_each_pair() -> None:
    table = means(subgroups="sex").add_comparison(
        "difference (ci)", "p-value", reference=TWO
    )
    assert [p.name for p in ts.plot.forest(table)._spec.panels] == [
        "5 mg minus Placebo (95% CI)", "10 mg minus Placebo (95% CI)",
        "10 mg minus 5 mg (95% CI)",
    ]  # fmt: skip


@pytest.mark.parametrize("to", ["Placebo", ["Placebo"], ("Placebo",)])
def test_one_reference_as_before(to: Any) -> None:
    made = means().add_comparison("difference (ci)", "p-value", reference=to)
    assert flat(only_page(made))[-2:] == ["10 mg minus Placebo (95% CI)", "p-value"]


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ({"reference": ["Placebo", "Placebo"]}, ["reference=", "'Placebo'", "twice"]),
        ({"reference": ["Placebo", "20 mg"]}, ["reference=", "'20 mg'"]),
        ({"reference": ["Placebo", 5]}, ["reference=", "text"]),
        ({"reference": []}, ["reference=", "empty"]),
        ({"reference": TWO, "groups": []}, ["groups=", "who is compared"]),
        ({"reference": "Placebo", "groups": "Placebo"}, ["groups=", "who is compared"]),
        ({"reference": TWO, "p_adjust": "dunnett"}, ["dunnett", "one reference",
        "holm"]),
    ],
)  # fmt: skip
def test_what_stops(said: dict[str, Any], words: list[str]) -> None:
    stops(lambda: means().add_comparison("p-value", **said), *words)
