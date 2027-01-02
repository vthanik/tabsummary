"""``.precision(p=".4f")``: the decimals of the p-values in a figure."""

import pickle
import re

import numpy as np
import pandas as pd
import pytest
from looking import texts

import tabsummary as ts
from tabsummary import InputError

RNG = np.random.default_rng(12)
ARMS, N = ["Placebo", "Low", "High"], 120
PEOPLE = pd.DataFrame(
    {
        "id": range(N), "arm": [ARMS[i % 3] for i in range(N)],
        "sex": ["F" if i // 3 % 2 else "M" for i in range(N)],
        "days": RNG.exponential(200, N).round() + 1, "died": RNG.integers(0, 2, N),
        "how": RNG.choice(["none", "relapse", "death"], N),
        "one": RNG.normal(0, 1, N),
        "alt": RNG.normal(30, 5, N) + [i % 3 for i in range(N)],
        "answer": np.where(RNG.random(N) < [0.3 + 0.1 * (i % 3) for i in range(N)],
                           "Yes", "No"),
    }
)  # fmt: skip
PEOPLE["two"] = PEOPLE["one"] / 4 + RNG.normal(0, 1, N)
PEOPLE["sick"] = (PEOPLE["one"] + PEOPLE["two"] + RNG.normal(0, 2, N) > 0).astype(int)
EVENTS = pd.DataFrame(
    [(i, ARMS[i % 3], t) for i in range(N) for t in ("Rash", "Cough", "Pain")
     if RNG.random() < 0.3], columns=["id", "arm", "term"],
)  # fmt: skip
SAID = {"by": "arm", "id": "id", "levels": {"arm": ARMS}}
ESTIMATES = pd.DataFrame(
    {"label": ["Women", "Men"], "estimate": [0.6, 0.8], "conf_low": [0.4, 0.6],
     "conf_high": [0.9, 1.1], "p": [0.01234, 0.2]}
)  # fmt: skip
STUDY = ts.subject_data(PEOPLE, id="id", by="arm", levels={"arm": ARMS})


def curves(**more):
    said = {"time": "days", "event": {"died": 1}}
    return ts.plot.survival(PEOPLE, **said, **SAID, **more)


def box(**more):
    return ts.plot.boxplot(PEOPLE, "alt", **SAID, **more)


def compared(plot, **more):
    return plot.add_comparison("p-value", **{"reference": "Placebo", **more})


PLOTS = {
    "survival": lambda: compared(curves()),
    "survival, all groups": lambda: curves().add_comparison("p-value"),
    "survival on pages": lambda: compared(curves(pages="sex")),
    "incidence": lambda: ts.plot.cumulative_incidence(
        PEOPLE,
        time="days",
        event={"how": "relapse"},
        competing={"how": "death"},
        **SAID,
    ),
    "box": lambda: compared(box()),
    "bracket": lambda: (
        box()
        .add_comparison("p-value", reference="all pairs")
        .add_bracket("Placebo", "High")
    ),
    "means": lambda: compared(ts.plot.means(PEOPLE, "alt", **SAID)),
    "bars": lambda: compared(ts.plot.bars(PEOPLE, "answer", **SAID)),
    "pairs": lambda: ts.plot.pairs(PEOPLE, ["alt", "one", "two"]).add_stats("p-value"),
    "scatter": lambda: ts.plot.scatter(PEOPLE, x="one", y="two").add_stats("p-value"),
    "forest": lambda: ts.plot.forest(ESTIMATES, p_value="p"),
    "volcano": lambda: STUDY.plot.volcano(EVENTS, "term", reference="Placebo"),
    "roc": lambda: ts.plot.roc(PEOPLE, ["one", "two"], event={"sick": 1}),
}


def printed(plot):
    """The p-values as text and as numbers, and everything that the figure shows."""
    rows = plot.results
    rows = rows[(rows["statistic"] == "p-value") & rows["value"].notna()]
    return rows, " | ".join(
        t for page in plot._pages() for t in texts(page._layout_of())
    )


def _text(value, decimals):
    least = 10.0**-decimals
    if value < least or value > 1 - least:
        return f"<{least:.{decimals}f}" if value < least else f">{1 - least}"
    return f"{value:.{decimals}f}"


@pytest.mark.parametrize("name", PLOTS)
def test_every_p_value_gets_four_decimals(name):
    plot = PLOTS[name]()
    before, seen = printed(plot)
    after, shown = printed(plot.precision(p=".4f"))
    assert len(before) and list(after["value"]) == list(before["value"])
    for value, old, new in zip(
        before["value"], before["text"], after["text"], strict=True
    ):
        assert old == (_text(value, 3))
        assert new == (_text(value, 4))
        if re.search(rf"(?<![\d.]){old}(?!\d)", seen):  # printed in the picture too
            assert new in shown
            assert seen != shown


def test_the_order_of_the_steps_does_not_matter():
    plot = curves()
    first = compared(plot.precision(p=".4f").title("T")).add_footnote("N")
    last = compared(plot.title("T")).add_footnote("N").precision(p=".4f")
    assert printed(first)[1] == printed(last)[1]
    assert first.numbers.equals(last.numbers)
    assert "T |" in printed(last)[1]
    # A bracket takes the text of the comparison, before it or after it.
    pairs = box().add_comparison("p-value", reference="all pairs")
    early = pairs.precision(p=".4f").add_bracket("Placebo", "High")
    late = pairs.add_bracket("Placebo", "High").precision(p=".4f")
    assert printed(early)[1] == printed(late)[1]
    assert re.search(r"p = 0\.\d{4}(?!\d)", printed(late)[1])


def test_the_look_and_the_size_stay():
    plot = compared(box()).theme("journal").layout(width=5).font(fontsize=8)
    new = plot.precision(p=".2f").precision(p=".4f")
    assert (new._size, new._theme, new._says) == (plot._size, plot._theme, plot._says)
    assert printed(new)[0]["text"].str.fullmatch(r"<?0\.\d{4}").all()


def test_the_next_figure_has_three_decimals_again():
    compared(box()).precision(p=".4f")
    assert printed(compared(box()))[0]["text"].str.fullmatch(r"0\.\d{3}").all()


def test_a_step_that_changes_nothing_stops():
    with pytest.raises(InputError, match=r'yet\. Add \.add_comparison\("p-value"\)'):
        curves().precision(p=".4f")._layout_of()
    with pytest.raises(InputError, match="histogram plot prints no p-value"):
        ts.plot.histogram(PEOPLE, "alt", id="id").precision(p=".4f")
    own = ts.plot.Figure(PEOPLE, x="one").add_points(y="two")
    with pytest.raises(InputError, match="calculates no p-value"):
        own.precision(p=".4f")
    table = (
        STUDY.table()
        .add_count("answer")
        .add_comparison(
            "risk ratio (ci)", "p-value", reference="Placebo", groups="High"
        )
    )
    with pytest.raises(
        InputError, match=r'write \.precision\(p="\.4f"\) after the table'
    ):
        ts.plot.forest(table).precision(p=".4f")


@pytest.mark.parametrize(
    ("words", "says"),
    [
        ({"p": 4}, r'For 4 decimals write \.precision\(p="\.4f"\)'),
        ({"p": "four"}, r'for example \.precision\(p="\.4f"\)'),
        ({"p": ".1%"}, "p is no percent"),
        ({"p": "data+1"}, "does not come from the decimals of your data"),
        ({"mean": ".2f"}, "mean"),
        ({}, "p="),
    ],
)
def test_a_wrong_format_names_the_right_one(words, says):
    with pytest.raises(InputError, match=says):
        compared(box()).precision(**words)


def test_an_editor_lists_the_step_only_where_it_works():
    assert "precision" in dir(box()) and "precision" in dir(PLOTS["roc"]())
    assert "precision" not in dir(ts.plot.histogram(PEOPLE, "alt", id="id"))


CALLED_AGAIN = {
    "scatter": lambda data: ts.plot.scatter(data, x="one", y="two"),
    "scatter on pages": lambda data: ts.plot.scatter(
        data, x="one", y="two", pages="sex"
    ),
    "scatter of a study": lambda data: ts.subject_data(
        data, id="id", by="arm"
    ).plot.scatter(x="one", y="two"),
    "roc": lambda data: ts.plot.roc(data, ["one", "two"], event={"sick": 1}),
    "pairs": lambda data: ts.plot.pairs(data, ["one", "two", "alt"]),
}


def p_values(plot):
    rows = plot.results
    return [*rows.loc[rows["statistic"] == "p-value", "value"]]


@pytest.mark.parametrize("name", CALLED_AGAIN)
def test_data_that_changed_later_change_no_p_value(name):
    """The step read the data of the user again, and the p-value was another one."""
    data = PEOPLE.copy()
    plot = CALLED_AGAIN[name](data)
    before = p_values(plot)
    data.loc[data["arm"] == "High", "one"] += 3
    assert before and p_values(plot.precision(p=".4f")) == before
    assert p_values(plot.precision(p=".4f").precision(p=".5f")) == before


@pytest.mark.parametrize("name", CALLED_AGAIN)
def test_a_figure_can_go_to_another_process(name):
    """A report that is pickled draws a picture of a plot that cannot be."""
    plot = CALLED_AGAIN[name](PEOPLE)
    there = pickle.loads(pickle.dumps(plot))
    assert p_values(there.precision(p=".4f")) == p_values(plot)
    assert texts(there.precision(p=".4f")._layout_of()) == texts(
        plot.precision(p=".4f")._layout_of()
    )


def test_a_figure_without_p_values_keeps_no_data_twice():
    assert ts.plot.histogram(PEOPLE, "alt")._make is None
    assert box()._make is None


def test_a_p_value_that_is_text_stays_as_it_is():
    plot = ts.plot.forest(ESTIMATES.assign(p=["<0.001", "0.2"]), p_value="p")
    assert "precision" not in dir(plot)
    with pytest.raises(InputError, match="text is printed as it is in the data"):
        plot.precision(p=".4f")


def test_a_forest_plot_of_a_table_does_not_list_the_step():
    table = STUDY.table().add_count("answer")
    table = table.add_comparison(
        "risk ratio (ci)", "p-value", reference="Placebo", groups="High"
    )
    plot = ts.plot.forest(table)
    assert "precision" not in dir(plot)
    with pytest.raises(InputError, match="after the table"):
        plot.precision(p=".4f")


def test_the_format_alone_does_not_say_of_which_numbers():
    """In a table it is the format of the means, and never of the p-values."""
    with pytest.raises(InputError, match=r"in front of '\.4f'\. .* p=, estimate=\."):
        compared(box()).precision(".4f")
    with pytest.raises(InputError, match="write which numbers"):
        compared(box()).precision()
