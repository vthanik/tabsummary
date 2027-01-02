"""``{sex}`` in each text of a figure, and the words of a theme of your own."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd
import pytest
import tabreport as tr
from looking import texts

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(40), "arm": ["A", "B"] * 20, "sex": ["F", "F", "M", "M"] * 10,
        "age": [40 + 7 * i % 41 for i in range(40)],
        "weight": [60 + 11 * i % 37 for i in range(40)],
        "days": [5.5 + 11 * i % 97 for i in range(40)],
        "died": [i % 3 // 2 for i in range(40)],
    }
)  # fmt: skip


def printed(plot: Any) -> list[str]:
    """All texts of each picture, one after the other."""
    return [" | ".join(texts(page._layout_of())) for page in plot._pages()]


@pytest.mark.parametrize(
    ("step", "words"),
    [
        ("add_footnote", {"text": "Only {sex}"}),
        ("x_axis", {"label": "Only {sex}"}),
        ("y_axis", {"label": "Only {sex}"}),
        ("legend", {"title": "Only {sex}"}),
        ("add_refline", {"y": 50, "label": "Only {sex}"}),
        ("add_shading", {"y": (45, 50), "label": "Only {sex}"}),
        ("add_text", {"text": "Only {sex}", "x": 70, "y": 50}),
        ("replace_text", {"texts": {"age": "Only {sex}"}}),
    ],
)
def test_each_text_names_the_value_of_its_page(step: str, words: Any) -> None:
    words = dict(words)
    first = [words.pop(k) for k in ("text", "texts") if k in words]
    plot = ts.plot.scatter(PEOPLE, x="weight", y="age", by="arm", pages="sex")
    women, men = printed(getattr(plot, step)(*first, **words))
    assert "Only F" in women and "Only M" in men
    assert "{" not in women + men


def test_other_braces_stay() -> None:
    plot = ts.plot.scatter(PEOPLE, x="weight", y="age", pages="sex")
    assert "{1, 2} F" in printed(plot.add_footnote("{1, 2} {sex}"))[0]
    alone = ts.plot.scatter(PEOPLE, x="weight", y="age")
    assert "{sex}" in printed(alone.add_footnote("{sex}"))[0]


@pytest.mark.parametrize("of_study", [True, False])
def test_the_words_of_a_theme_are_in_the_figure(of_study: bool) -> None:
    ours = (
        tr.Theme()
        .replace_text({"Number at risk": "Patients at risk", "Only in a table": "x"})
        .formats(decimal_mark=",")
    )
    study = ts.subject_data(PEOPLE, id="id", by="arm")
    study = study.plot_theme(ours) if of_study else study
    plot = study.plot.survival(time="days", event={"died": 1})
    plot = plot if of_study else plot.theme(ours)
    (text,) = printed(plot)
    assert "Patients at risk" in text and "Number at risk" not in text
    (own,) = printed(plot.replace_text({"Number at risk": "Women at risk"}))
    assert "Women at risk" in own and "Patients at risk" not in own
    (comma,) = printed(plot.add_comparison("hazard ratio (ci)", reference="A"))
    assert re.search(r"Hazard ratio.*\d,\d\d", comma)


def test_markdown_stays_markdown() -> None:
    """A bold word, and no stars, in the title and in a note."""
    plot = ts.plot.scatter(PEOPLE, x="weight", y="age", pages="sex")
    said = tr.markdown("**Only** {sex}")
    for one in (plot.title(said), plot.add_footnote(said)):
        assert "Only F" in printed(one)[0] and "*" not in printed(one)[0]


@pytest.mark.parametrize("word", ["sx", "SEX", "Sex", "sexx", "set"])
@pytest.mark.parametrize("step", ["title", "add_footnote", "y_axis"])
def test_a_word_that_is_nearly_a_page_variable_stops(step: str, word: str) -> None:
    plot = ts.plot.scatter(PEOPLE, x="weight", y="age", by="arm", pages="sex")
    with pytest.raises(ts.InputError, match="Did you mean 'sex'") as said:
        if step == "y_axis":
            _ = printed(plot.y_axis(label=f"Only {{{word}}}"))
        else:
            _ = printed(getattr(plot, step)(f"Only {{{word}}}"))
    assert f"{{{word}}}" in str(said.value)


def test_braces_that_are_no_page_variable_stay() -> None:
    plot = ts.plot.scatter(PEOPLE, x="weight", y="age", by="arm", pages="sex")
    for text in ("{1, 2}", "{}", "{x}", "{weight}", "{sets of}", "{es}"):
        assert text in printed(plot.add_footnote(text))[0]
    short = PEOPLE.rename(columns={"sex": "g"})
    plot = ts.plot.scatter(short, x="weight", y="age", by="arm", pages="g")
    assert "{x}" in printed(plot.add_footnote("{x} {g}"))[0]
    with pytest.raises(ts.InputError, match="Did you mean 'g'"):
        _ = printed(plot.add_footnote("{G}"))


@pytest.mark.parametrize("value", ["{sex}", "{Sex}"])
def test_a_text_of_the_data_stays_as_it_is(value: str) -> None:
    """A group, a panel and a value with this name, beside a label that is filled."""
    data = PEOPLE.assign(site=[value, "S2", "S2", value] * 10)
    words: dict[str, Any] = {"pages": "sex", "labels": {"age": "Age of {sex}"}}
    for plot in (
        ts.plot.scatter(data, x="weight", y="age", by="site", **words),
        ts.plot.boxplot(data, y="age", by="arm", panels="site", **words),
        ts.subject_data(data, id="id", by="site").plot.boxplot(y="age", **words),
    ):
        women, men = printed(plot)
        assert value in women and value in men
        assert "Age of F" in women and "Age of M" in men
