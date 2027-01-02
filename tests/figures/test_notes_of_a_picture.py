"""With ``per_page=``, each picture has the notes on the limits of its own panels.

The shares are counted by hand from the table below: 2 arms with 7 subjects at 3 weeks
are 42 values in a panel, 14 of them at one week.
"""

import numpy as np
import pandas as pd
import pytest

import tabsummary as ts

LAB = pd.DataFrame([
    {"who": f"{arm}{i}", "arm": arm, "test": test, "week": week,
     "value": low + 4 * i + week, "other": low + 3 * i, "lower": low, "upper": high}
    for test, low, high in (("ALP", 44.0, 147.0), ("ALT", 7.0, 40.0),
                            ("AST", 9.0, 35.0))
    for arm in "AB" for i in range(7) for week in (0, 4, 8)
])  # fmt: skip
LAB.loc[LAB["test"] == "ALP", "lower"] = np.nan
LAB.loc[(LAB["test"] == "ALT") & (LAB["week"] == 4), "lower"] = np.nan
LAB.loc[(LAB["test"] == "AST") & (LAB["arm"] == "A"), "upper"] = np.nan
NO_LOWER = "No lower limit of normal in the data: ALP."
ALT = "Without a lower limit of normal in the data: 14 of 42 values (ALT)."
AST = "Without an upper limit of normal in the data: 21 of 42 values (AST)."


def draw(name="boxplot", **words):
    said = {"x": "week", "by": "arm", "id": "who", "low": "lower", "high": "upper"}
    return getattr(ts.plot, name)(LAB, "value", panels="test", **said | words)


def missing(plot):
    """By picture, what its notes say on values without a limit."""
    return [[n for n in p.notes if "in the data" in n] for p in plot._pages()]


@pytest.mark.parametrize("name", ["boxplot", "means", "lines"])
def test_each_picture_has_the_notes_of_its_own_panels(name):
    assert missing(draw(name)) == [[NO_LOWER, ALT, AST]]
    assert missing(draw(name, per_page=2)) == [[NO_LOWER, ALT], [AST]]
    assert missing(draw(name, per_page=1)) == [[NO_LOWER], [ALT], [AST]]


def test_a_note_on_several_panels_names_those_of_the_picture():
    lab = LAB.assign(lower=np.nan)
    plot = ts.plot.boxplot(lab, "value", x="week", panels="test", per_page=2, id="who",
                           by="arm", low="lower")  # fmt: skip
    head = "No lower limit of normal in the data"
    assert missing(plot) == [[f"{head}: ALP, ALT."], [f"{head}: AST."]]


def test_the_line_is_that_of_the_picture():
    lines = [[n for n in p.notes if "Dashed" in n] for p in draw(per_page=1)._pages()]
    ends = [line[0].partition("Dashed ")[2] for line in lines]
    assert ends == [
        "line = upper limit of normal.", "lines = lower and upper limit of normal.",
        "lines = lower and upper limit of normal.",
    ]  # fmt: skip


def test_pages_and_pictures_together():
    plot = draw(pages="arm", by=None, per_page=2)
    half = "Without a lower limit of normal in the data: 7 of 21 values (ALT)."
    none = "No upper limit of normal in the data: AST."
    assert missing(plot) == [[NO_LOWER, half], [none], [NO_LOWER, half], []]


def test_a_note_on_one_column_stands_on_its_picture():
    """Two columns are two plots. Only ``value`` lacks a value."""
    lab = LAB[LAB["test"] == "ALT"].copy()
    lab.loc[(lab["who"] == "A0"), "value"] = np.nan
    plot = ts.plot.boxplot(lab, ["value", "other"], x="week", by="arm", id="who",
                           per_page=1)  # fmt: skip
    one, two = ([n for n in p.notes if n.startswith("value:")] for p in plot._pages())
    assert one and not two
