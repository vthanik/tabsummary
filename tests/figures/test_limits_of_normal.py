"""``low=`` and ``high=``: the limits of normal as lines, one pair in each panel."""

import pandas as pd
import pytest
from looking import faults

import tabsummary as ts
from tabsummary._errors import InputError

LIMITS = {"ALT": (7.0, 40.0), "AST": (10.0, 35.0), "ALP": (44.0, 147.0)}
LAB = pd.DataFrame([
    {"who": f"{arm}{i}", "arm": arm, "sex": "FM"[i % 2], "test": test, "week": week,
     "value": low + 4 * i + week, "lower": low, "upper": high}
    for test, (low, high) in LIMITS.items()
    for arm in "AB" for i in range(7) for week in (0, 4, 8)
])  # fmt: skip
FIGURES = {"boxplot": ts.plot.boxplot, "means": ts.plot.means, "lines": ts.plot.lines}


def draw(name, data=LAB, **words):
    said = {"x": "week", "by": "arm", "id": "who", "low": "lower", "high": "upper"}
    return FIGURES[name](data, "value", **said | words)


def lines(plot):
    """By panel the values of the limits."""
    out = {}
    for ref in plot._spec.refs:
        if ref.axis == "y" and ref.at != (0.0,):
            out.setdefault(ref.panel, []).append(ref.at[0])
    return {k: tuple(v) for k, v in out.items()}


@pytest.mark.parametrize("name", FIGURES)
def test_each_panel_has_its_own_limits(name):
    plot = draw(name, panels="test")
    assert lines(plot) == LIMITS
    page = plot._layout_of()
    assert faults(page) == []
    assert "Dashed lines = lower and upper limit of normal." in " ".join(page.notes)
    drawn = [s for s in page.strokes if s.part == "reflines"]
    assert len(drawn) == 6


@pytest.mark.parametrize("name", FIGURES)
def test_one_figure_says_the_numbers(name):
    plot = draw(name, where={"test": "ALT"})
    assert lines(plot) == {"": (7.0, 40.0)}
    assert "Dashed line = lower limit of normal (7)." in " ".join(plot.notes)
    assert "Dashed line = upper limit of normal (40)." in " ".join(plot.notes)
    hidden = plot.reflines(visible=False)
    assert not [n for n in hidden.notes if "limit" in n]


def test_a_limit_is_the_line_of_add_refline():
    one = draw("boxplot", where={"test": "ALT"}, low=None, high=40)
    two = draw("boxplot", where={"test": "ALT"}, low=None, high=None)
    with_line = two.add_refline(y=40)
    assert [s for s in one._layout_of().strokes if s.part == "reflines"] == [
        s for s in with_line._layout_of().strokes if s.part == "reflines"
    ]


@pytest.mark.parametrize("name", FIGURES)
def test_several_limits_in_a_panel_stop(name):
    by_sex = LAB.assign(upper=LAB["upper"] - 5 * (LAB["sex"] == "F"))
    says = r"high=: upper holds 2 different limits in the panel 'ALP' \(142, 147\)"
    with pytest.raises(InputError, match=says):
        draw(name, by_sex, panels="test")
    with pytest.raises(InputError, match=r"high=: upper holds 2 different limits \(35"):
        draw(name, by_sex, where={"test": "ALT"})
    women = draw(name, by_sex, panels="test", where={"sex": "F"})
    assert lines(women)["ALT"] == (7.0, 35.0)


def test_limits_of_values_that_are_not_shown_do_not_count():
    later = LAB.assign(upper=LAB["upper"] + (LAB["week"] == 8))
    shown = {"where": {"test": "ALT", "week": [0, 4]}}
    assert lines(draw("means", later, **shown)) == {"": (7.0, 40.0)}


def test_a_panel_without_a_limit_has_no_line_and_a_note():
    some = LAB.assign(lower=LAB["lower"].where(LAB["test"] != "ALP"))
    plot = draw("boxplot", some, panels="test")
    assert lines(plot)["ALP"] == (147.0,)
    assert "No lower limit of normal in the data: ALP." in plot.notes


def test_in_a_horizontal_figure_the_lines_stand_upright():
    plot = draw("boxplot", panels="test", horizontal=True)
    assert {r.axis for r in plot._spec.refs} == {"x"}
    assert faults(plot._layout_of()) == []


@pytest.mark.parametrize(
    ("words", "says"),
    [
        ({"high": "uper"}, "high=: there is no variable 'uper'"),
        ({"high": True}, "high=: write a variable or a number, not True"),
        ({"high": "arm"}, "high=: arm must be numeric"),
        ({"relative_to": "A"}, r"leave out relative_to="),
    ],
)
def test_what_is_no_limit(words, says):
    with pytest.raises(InputError, match=says):
        draw("means", where={"test": "ALT"}, **words)


# ---- the limits are not there, exchanged, or 0. LAB has 14 subjects, 8 of them F, and
# each has 3 visits: 24 of the 42 values of a test are of women.


@pytest.mark.parametrize("name", FIGURES)
def test_a_note_counts_the_values_without_a_limit(name):
    some = LAB.assign(upper=LAB["upper"].where(LAB["sex"] == "M"))
    plot = draw(name, some, where={"test": "ALT"})
    assert lines(plot) == {"": (7.0, 40.0)}
    says = "Without an upper limit of normal in the data: 24 of 42 values."
    assert says in plot.notes
    alt = some["test"] == "ALT"
    both = some.assign(upper=some["upper"].where(alt, LAB["upper"]))
    both["lower"] = both["lower"].where((both["test"] != "AST") | (both["week"] > 0))
    notes = draw(name, both, panels="test").notes
    assert "Without an upper limit of normal in the data: 24 of 42 values (ALT)." in (
        notes
    )
    assert "Without a lower limit of normal in the data: 14 of 42 values (AST)." in (
        notes
    )
    assert not [n for n in draw(name, panels="test").notes if "Without" in n]


def test_a_value_that_is_not_shown_does_not_count_as_one_without_a_limit():
    some = LAB.assign(upper=LAB["upper"].where(LAB["sex"] == "M"))
    some.loc[(some["who"] == "A0") & (some["week"] == 4), "value"] = None
    notes = draw("boxplot", some, where={"test": "ALT"}).notes
    assert "Without an upper limit of normal in the data: 23 of 41 values." in notes
    pooled = {"A": "A", "B": "B", "Both": ["A", "B"]}  # still each value once
    more = {"levels": {"arm": pooled}}
    notes = draw("boxplot", some, where={"test": "ALT"}, **more).notes
    assert "Without an upper limit of normal in the data: 23 of 41 values." in notes


@pytest.mark.parametrize("name", FIGURES)
def test_exchanged_limits_stop(name):
    with pytest.raises(InputError, match=r"the lower limit 40 is above .* limit 7\."):
        draw(name, where={"test": "ALT"}, low="upper", high="lower")
    only = LAB.assign(upper=LAB["upper"].where(LAB["test"] != "AST", 5))
    says = r"the lower limit 10 is above the upper limit 5 in the panel 'AST'\."
    with pytest.raises(InputError, match=says):
        draw(name, only, panels="test")
    same = draw(name, where={"test": "ALT"}, low=7, high=7)
    assert lines(same) == {"": (7.0, 7.0)}


def test_a_line_at_0_on_a_log_axis_says_whose_it_is():
    plot = draw("boxplot", where={"test": "ALT"}, low=0)
    with pytest.raises(InputError, match=r"low= is at 0, .* Leave low= out\."):
        plot.y_axis(scale="log")._layout_of()
    plot = draw("boxplot", where={"test": "ALT"}).add_refline(y=0)
    with pytest.raises(InputError, match=r"add_refline\(\) is at 0, which"):
        plot.y_axis(scale="log")._layout_of()
    with pytest.raises(InputError, match=r"limits= starts at 0, which"):
        plot.y_axis(scale="log", limits=(0, None))._layout_of()
    zero = LAB.assign(value=LAB["value"] - 7)  # the least value is 0 now
    with pytest.raises(InputError, match=r"the data hold 0, .*limits=\(0\.1, None\)"):
        draw("boxplot", zero, where={"test": "ALT"}).y_axis(scale="log")._layout_of()


def test_a_message_says_which_page_it_is_about():
    women = LAB["sex"] == "F"
    two = LAB.assign(upper=LAB["upper"] - 5 * (women & (LAB["week"] == 8)))
    with pytest.raises(InputError, match=r" This is the page sex = F\.$"):
        draw("boxplot", two, where={"test": "ALT"}, pages="sex")
    with pytest.raises(InputError) as error:  # every page has the same fault
        draw("boxplot", where={"test": "ALT"}, pages="sex", low="upper", high="lower")
    assert "This is the page" not in str(error.value)


def test_a_page_has_no_name_if_all_pages_have_the_same_kind_of_fault():
    """The texts differ: each names a subject of its own page."""
    people = pd.DataFrame({"who": [*"abcd"], "sex": [*"FFMM"], "arm": [*"ABAB"]})
    study = ts.subject_data(people, id="who", by="arm")
    twice = pd.DataFrame({"who": [*"abcd"] * 2, "week": [0] * 8, "value": range(8)})
    with pytest.raises(InputError) as error:
        study.plot.boxplot(twice, "value", x="week", pages="sex")
    assert str(error.value).startswith("Subject a has 2 values")
    assert "This is the page" not in str(error.value)
    some = twice[~twice["who"].isin(["c", "d"]) | (twice["value"] < 4)]
    with pytest.raises(InputError, match=r" This is the page sex = F\.$"):
        study.plot.boxplot(some, "value", x="week", pages="sex")
