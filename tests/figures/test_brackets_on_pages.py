"""``.add_bracket()`` with ``pages=``: each page has its own, from its own data."""

import pandas as pd
import pytest
from looking import faults, texts
from scipy.stats import mannwhitneyu

import tabsummary as ts
from tabsummary._errors import InputError

PEOPLE = pd.DataFrame({
    "id": range(90), "arm": ["A", "B", "C"] * 30, "sex": ["F", "M", "F", "M", "M"] * 18,
    "value": [50 + 17 * i % 41 + 9 * (i % 3) * (i % 5 in (0, 2)) for i in range(90)],
})  # fmt: skip


def draw(data=PEOPLE, **words):
    return ts.plot.boxplot(data, "value", id="id", by="arm", pages="sex", **words)


def over(plot):
    """The texts of the brackets on each page."""
    return [[b.text for b in p._spec.brackets] for p in plot._pages()]


def p_of(sex, arm):
    here = PEOPLE[PEOPLE["sex"] == sex]
    a, b = (here.loc[here["arm"] == g, "value"] for g in ("A", arm))
    return mannwhitneyu(a, b, method="asymptotic").pvalue


def test_each_page_has_the_p_values_of_its_own_data():
    plot = draw().add_comparison("p-value", reference="A").add_bracket()
    found = over(plot)
    assert [len(v) for v in found] == [2, 2]
    for sex, page in zip("FM", found, strict=True):
        for arm, text in zip("BC", page, strict=True):
            assert float(text.split()[-1]) == pytest.approx(p_of(sex, arm), abs=6e-4)
    for page in plot._pages():
        assert faults(page._layout_of()) == []
        assert sum(t.startswith("p =") for t in texts(page._layout_of())) == 2


def test_a_look_is_for_the_bracket_on_every_page():
    plot = draw().add_bracket("A", "B", text="n.s.").add_bracket("A", "C", text="*")
    assert over(plot) == [["n.s.", "*"]] * 2
    keys = [[b.key for b in p._spec.brackets] for p in plot._pages()]
    assert keys[0] == keys[1] and len({*keys[0]}) == 2


def test_the_text_can_name_the_page():
    plot = draw().add_comparison("p-value", reference="A")
    new = over(plot.add_bracket("A", "B", text="{sex}: p = {p-value}"))
    assert [v[0][:7] for v in new] == ["F: p = ", "M: p = "]
    assert over(draw().add_bracket("A", "B", text="Only {sex}")) == [
        ["Only F"], ["Only M"],
    ]  # fmt: skip
    with pytest.raises(InputError, match=r"\{p\} is not known"):
        plot.add_bracket("A", "B", text="{p}")


def test_a_page_without_one_of_the_groups_has_no_bracket_for_it():
    data = PEOPLE[(PEOPLE["sex"] == "M") | (PEOPLE["arm"] != "B")]
    plot = draw(data).add_comparison("p-value", reference="A").add_bracket()
    assert [len(v) for v in over(plot)] == [1, 2]
