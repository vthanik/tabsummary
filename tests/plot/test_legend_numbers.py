"""``legend_numbers=``: which numbers stand beside the names, and how they print."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from reading import check_readable
from test_dose_response import trial
from test_line_types import BY, DRAW, LABS, PEOPLE

import tabular_summary as ts
from tabular_summary import InputError


def legend(plot: ts.plot.Figure) -> tuple[tuple[str, ...], list[tuple[str, ...]]]:
    (one,) = plot._draft.sections
    return one.heads, [e.cells for e in one.entries]


def scatter(said: Any, **more: Any) -> ts.plot.Figure:
    return DRAW["scatter"](legend_numbers=said, **more)


def numbers(name: str, kind: str) -> ts.stat.Answer:
    own = PEOPLE[PEOPLE["arm"] == name]
    if kind == "r":
        return ts.stat.correlation(own["x"], own["y"])
    return ts.stat.linear(own["y"], own[["x"]])


def test_nothing_said_is_all() -> None:
    heads, cells = legend(scatter(True))
    assert heads == ("arm", "n", "r (95% CI)", "Slope (95% CI)")
    assert [len(c) for c in cells] == [3, 3]


def test_words_choose_and_order() -> None:
    heads, cells = legend(scatter(["slope", "n"]))
    assert heads == ("arm", "Slope (95% CI)", "n")
    assert [c[1] for c in cells] == ["12", "12"]


def test_only_the_names() -> None:
    heads, cells = legend(scatter(False))
    assert heads == () and cells == [(), ()]


def test_a_text_with_braces() -> None:
    heads, cells = legend(scatter("{r:.3f}"))
    assert heads == ("arm", "r")
    for name, (cell,) in zip("AB", cells, strict=True):
        assert float(cell.replace("\N{MINUS SIGN}", "-")) == pytest.approx(
            numbers(name, "r").estimate, abs=0.0005
        )


def test_the_limits_belong_to_the_number_in_front() -> None:
    plot = scatter({"Correlation": "{r:.2f} [{low:.2f} to {high:.2f}]"})
    heads, cells = legend(plot)
    assert heads == ("arm", "Correlation")
    answer = numbers("A", "r")
    low, high = (f"{v:.2f}".replace("-", "\N{MINUS SIGN}") for v in
                 (answer.conf_low, answer.conf_high))  # fmt: skip
    assert f"[{low} to {high}]" in cells[0][0]
    check_readable(plot)


def test_a_decimal_comma() -> None:
    _, cells = legend(scatter("{slope:.1f} ({low:.1f}, {high:.1f})", decimal_mark=","))
    assert "." not in cells[0][0] and "; " in cells[0][0]


def test_the_lines_of_a_distribution() -> None:
    said: dict[str, Any] = {"x_lines": {45: "", 55: ""}, **BY}
    plot = ts.plot.ecdf(PEOPLE, "x", legend_numbers=["{count}/{n}"], **said)
    heads, cells = legend(plot)
    assert len(heads) == 3
    own = PEOPLE[PEOPLE["arm"] == "A"]["x"]
    assert cells[0] == (f"{(own <= 45).sum()}/12", f"{(own <= 55).sum()}/12")


@pytest.mark.parametrize(
    ("said", "message"),
    [
        ("slop", "Did you mean 'slope'"),
        ("{rr}", "'rr' is not known"),
        ("{r:2}", r"\{r:\.2f\}"),
        ({"n": 3}, "write a text"),
    ],
)
def test_it_stops_with_help(said: Any, message: str) -> None:
    with pytest.raises(InputError, match=message):
        scatter(said)


def test_a_number_that_this_figure_does_not_have() -> None:
    with pytest.raises(InputError, match="'slope' needs line=True"):
        ts.plot.scatter(PEOPLE, "x", "y", legend_numbers=["slope"], **BY)
    with pytest.raises(InputError, match="no legend with several groups"):
        ts.plot.scatter(PEOPLE, "x", "y", legend_numbers=["r"])


# ---- roc, shift, hys_law and dose_response

LATER = PEOPLE.assign(before=PEOPLE["x"].to_numpy()[::-1])
DOSES = trial().query("arm == 'New drug'").assign(site=lambda d: d["id"] % 4 // 2)


def roc(said: Any = True, **more: Any) -> ts.plot.Figure:
    more = {"best_cut": True, **BY, **more}
    return ts.plot.roc(PEOPLE, "x", event={"ill": 1}, legend_numbers=said, **more)


def shift(said: Any = True, **more: Any) -> ts.plot.Figure:
    more = {"high": 55, "low": 45, **BY, **more}
    return ts.plot.shift(LATER, "x", start="before", legend_numbers=said, **more)


def hys_law(said: Any = True, **more: Any) -> ts.plot.Figure:
    more = {"test": "test", "liver": "ALT", "bilirubin": "BILI", **BY, **more}
    return ts.plot.hys_law(LABS, "v", upper=20, legend_numbers=said, **more)


def dose_response(said: Any = True, **more: Any) -> ts.plot.Figure:
    more = {"fit": "emax", "id": "id", "by": "sex", **more}
    return ts.plot.dose_response(DOSES, "y", dose="dose", legend_numbers=said, **more)


OTHERS = {
    "roc": roc, "shift": shift, "hys_law": hys_law, "dose_response": dose_response,
}  # fmt: skip
WORDS = {
    "roc": {
        "n": "n", "events": "Events", "area": "Area (95% CI)", "best cut": "Best cut",
        "sensitivity": "Sensitivity", "specificity": "Specificity",
    },
    "shift": {"n": "n", "high": "Became high", "low": "Became low"},
    "hys_law": {"n": "n", "possible": "Possible Hy's law"},
    "dose_response": {"ed50": "ED50 (95% CI)"},
}  # fmt: skip


@pytest.mark.parametrize("name", OTHERS)
def test_each_word_gives_its_column(name: str) -> None:
    known, draw = WORDS[name], OTHERS[name]
    heads, all_ = legend(draw())
    assert heads[1:] == tuple(known.values())
    for i, (word, head) in enumerate(known.items()):
        got, cells = legend(draw(word))
        assert got == (heads[0], head)
        assert cells == [(c[i],) for c in all_]
    got, cells = legend(draw([*known][::-1]))
    assert got == (heads[0], *[*known.values()][::-1])
    assert cells == [c[::-1] for c in all_]


@pytest.mark.parametrize("name", OTHERS)
def test_only_the_names_of_the_others(name: str) -> None:
    plot = OTHERS[name](False)
    (one,) = plot._draft.sections
    assert one.heads == () and [e.cells for e in one.entries] == [(), ()]
    assert one.title == legend(OTHERS[name]())[0][0]
    check_readable(plot)


PLAIN = str.maketrans("\N{MINUS SIGN}", "-")


def test_the_numbers_of_a_roc_curve() -> None:
    plot = roc(
        {
            "Area": "{area:.3f} [{low:.3f} to {high:.3f}]",
            "With event": "{events}/{n}",
            "Cut": "{best cut:.1f}: {sensitivity:.3f} and {specificity:.3f}",
            "Raw cut": "{best cut}",
        }
    )
    heads, cells = legend(plot)
    assert heads == ("x by arm", "Area", "With event", "Cut", "Raw cut")
    for name, got in zip("AB", cells, strict=True):
        own = PEOPLE[PEOPLE["arm"] == name]
        answer = ts.stat.roc(own["ill"], own["x"])
        area = answer.estimate, answer.conf_low, answer.conf_high
        assert got[0] == "{:.3f} [{:.3f} to {:.3f}]".format(*area)
        assert got[1] == f"{own['ill'].sum()}/{len(own)}"
        cut, a, b, _ = answer.more["best"]
        assert got[2:] == (f"{cut:.1f}: {a:.3f} and {b:.3f}", f"{cut:.1f}")
    check_readable(plot)


@pytest.mark.filterwarnings("ignore:.*the area of")
def test_a_low_score_keeps_its_sign_in_the_best_cut() -> None:
    _, cells = legend(roc(["best cut", "{best cut:.1f}"], event_when="low"))
    for text, number in cells:
        assert text == f"\N{LESS-THAN OR EQUAL TO} {number}"


def test_a_curve_without_events_has_no_numbers() -> None:
    data = PEOPLE.assign(ill=PEOPLE["ill"].where(PEOPLE["arm"] == "A", 0))
    said = ["{events}", "{area:.3f} ({low:.3f})", "{best cut}", "{sensitivity:.1f}"]
    plot = ts.plot.roc(
        data, "x", event={"ill": 1}, best_cut=True, legend_numbers=said, **BY
    )
    assert legend(plot)[1][1] == ("0", "NE", "NE", "NE")


def became(name: str, over: bool) -> tuple[int, int]:
    own = LATER[LATER["arm"] == name]
    could = own[own["before"] <= 55] if over else own[own["before"] >= 45]
    went = could["x"] > 55 if over else could["x"] < 45
    return int(went.sum()), len(could)


def test_who_became_high_and_low() -> None:
    said = {"Up": "{high}/{high_of}", "Down": "{low}/{low_of}", "Of all": "{high}/{n}"}
    plot = shift([*said.values(), "{n}: {low}"])
    heads, cells = legend(plot)
    assert heads == ("arm", "Became high", "Became low", "Became high", "n")
    for name, got in zip("AB", cells, strict=True):
        up, down = became(name, True), became(name, False)
        assert up[0] and down[0]
        assert got == (
            "{}/{}".format(*up), "{}/{}".format(*down), f"{up[0]}/12", f"12: {down[0]}"
        )  # fmt: skip
    assert legend(shift(said))[0] == ("arm", *said)
    check_readable(plot)


def test_the_possible_cases() -> None:
    plot = hys_law({"Cases": "{possible} of {n}"})
    heads, cells = legend(plot)
    assert heads == ("arm", "Cases")
    found = plot.numbers.groupby("group")["possible"].sum()
    assert found.sum() > 0
    assert cells == [(f"{found[name]} of 12",) for name in "AB"]
    check_readable(plot)


def test_the_dose_with_half_of_the_effect() -> None:
    plot = dose_response({"Half": "{ed50:.3f} [{low:.3f}, {high:.3f}]", "Dose": "ed50"})
    heads, cells = legend(plot)
    assert heads == ("sex", "Half", "Dose")
    for name, got in zip(("Men", "Women"), cells, strict=True):
        own = plot.numbers[plot.numbers["group"] == name].iloc[0]
        three = own["ed50"], own["ed50_low"], own["ed50_high"]
        assert got[0].translate(PLAIN) == "{:.3f} [{:.3f}, {:.3f}]".format(*three)
    assert legend(dose_response("{ed50:.1f}"))[0] == ("sex", "ED50")
    check_readable(plot)


@pytest.mark.parametrize(
    ("name", "said", "message"),
    [
        ("roc", "aera", "Did you mean 'area'"),
        ("roc", "best_cut", "Did you mean 'best cut'"),
        ("roc", "{event}", "'event' is not known here. Did you mean 'events'"),
        ("shift", "hihg", "Did you mean 'high'"),
        ("shift", "{high} of {hihg_of}", "Did you mean 'high_of'"),
        ("hys_law", "posible", "Did you mean 'possible'"),
        ("dose_response", "ed05", "Did you mean 'ed50'"),
    ],
)
def test_a_wrong_word_of_the_others(name: str, said: str, message: str) -> None:
    with pytest.raises(InputError, match=message):
        OTHERS[name](said)


@pytest.mark.filterwarnings("ignore:.*the area of")
@pytest.mark.parametrize(
    ("name", "said", "more", "message"),
    [
        ("roc", "best cut", {"best_cut": False}, "'best cut' needs best_cut=True"),
        ("roc", "{specificity:.2f}", {"best_cut": False}, "needs best_cut=True"),
        ("roc", "area", {"panels": "dose"}, "'area' needs one plot, not panels="),
        ("shift", "high", {"high": None}, "'high' needs high="),
        ("shift", "{low}", {"low": None}, "'low' needs low="),
        ("shift", "{high} and {low}", {"low": None}, "'low' needs low="),
        ("shift", "{high_of}", {"high": None}, "'high_of' needs high="),
        ("shift", "low", {"panels": "dose"}, "'low' needs one plot, not panels="),
        ("dose_response", "ed50", {"fit": None}, "'ed50' needs fit="),
        ("dose_response", "ed50", {"panels": "site"}, "needs one plot, not panels="),
    ],
)
def test_a_word_that_needs_more(
    name: str, said: str, more: dict[str, Any], message: str
) -> None:
    with pytest.raises(InputError, match=message):
        OTHERS[name](said, **more)


@pytest.mark.filterwarnings("ignore:.*the area of")
def test_the_groups_of_small_figures_keep_their_names() -> None:
    """With panels there is one legend for all, without the numbers of one panel."""
    for said in (True, False):
        plot = roc(said, panels="dose")
        assert legend(plot) == ((), [(), ()])
    (one,) = shift(True, panels="dose")._draft.sections
    assert [e.label for e in one.entries] == ["A (n = 12)", "B (n = 12)"]
    (one,) = shift(False, panels="dose")._draft.sections
    assert [e.label for e in one.entries] == ["A", "B"]
    assert legend(shift("n", panels="dose")) == (("arm", "n"), [("12",), ("12",)])


@pytest.mark.parametrize("name", ["roc", "shift"])
def test_one_line_without_numbers_needs_no_legend(name: str) -> None:
    draw = OTHERS[name]
    assert len(draw("n", by=None)._draft.sections) == 1
    assert not draw(False, by=None)._draft.sections


@pytest.mark.parametrize("name", ["hys_law", "dose_response"])
def test_no_legend_no_numbers(name: str) -> None:
    with pytest.raises(InputError, match="no legend with several groups"):
        OTHERS[name]("n", by=None)


def test_a_roc_curve_without_numbers_still_names_its_score() -> None:
    said = {"labels": {"x": "Bilirubin"}, "best_cut": False}
    for by in ("arm", None):
        assert "Score: Bilirubin." in roc(False, by=by, **said).notes
        assert "Score: Bilirubin." not in roc("n", by=by, **said).notes


# ---- a note about a number that nobody sees is not needed


@pytest.mark.parametrize(
    ("draw", "text", "shown", "gone"),
    [
        (roc, "DeLong", [True, "area", "{area:.2f} [{low:.2f}]"], ["n", "{area:.2f}"]),
        (shift, "Became high", [True, "high", {"H": "{high}/{high_of}"}], ["n", "low"]),
        (shift, "Became low", ["low", "{low_of}"], [True, "n", "high"]),
        (shift, "low is defined likewise", [True, ["high", "low"]], ["high", "low"]),
        (dose_response, "ED50", [True, "ed50"], []),
    ],
)
def test_the_notes_explain_only_what_the_legend_prints(
    draw: Any, text: str, shown: list[Any], gone: list[Any]
) -> None:
    for said in shown:
        assert text in " ".join(draw(said).notes), said
    for said in [*gone, False]:
        assert text not in " ".join(draw(said).notes), said


def test_with_panels_the_notes_stay_for_the_numbers_above_each_plot() -> None:
    data = pd.concat([LATER.assign(test="one"), LATER.assign(test="two")])
    more: dict[str, Any] = {"panels": "test", "start": "before", "high": 55, **BY}
    plot = ts.plot.shift(data, "x", legend_numbers=False, **more)
    assert "Became high" in " ".join(plot.notes)
