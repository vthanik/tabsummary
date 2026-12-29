"""Stars behind p-values and behind effects."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd
import polars as pl
import pytest
import tabular_report as tr
from scipy import stats

import tabular_summary as ts

DATA = Path(__file__).resolve().parents[2] / "docs/examples/data"
LUNG = pd.read_csv(DATA / "lung.csv")
BIRTHS = pd.read_csv(DATA / "births.csv")
PENGUINS = pd.read_csv(DATA / "penguins.csv")
NOTE = "* p < 0.05, ** p < 0.01, *** p < 0.001."
SIZES = {"bill_length": "Bill", "body_mass": "Mass"}
SHARES = {"Died": {"died": 1}, "Ill": {"ecog": ">=2"}}


def sizes(data: Any = PENGUINS) -> ts.Result:
    levels = {"species": ["Adelie", "Chinstrap", "Gentoo"]}
    table = ts.summary(data, SIZES, by="species", levels=levels, missing=False)
    return table.stats("mean (sd)")


def shares() -> ts.Result:
    return ts.summary(LUNG, flags=SHARES, by="sex")


def births(count: int = 3, **more: Any) -> Any:
    names = {"smokes": "Smokes", "race": "Race", "age": "Age"}
    return ts.model(
        BIRTHS, kind="linear", value="birth_weight",
        predictors=dict([*names.items()][:count]),
        levels={"smokes": ["no", "yes"], "race": ["White", "Black", "Other"]}, **more,
    )  # fmt: skip


def with_p(*values: float, **more: Any) -> list[str]:
    """What stands in the column p for these p-values."""
    data = pd.DataFrame({"arm": ["A", "A", "B", "B"]})
    names = [f"x{i}" for i in range(len(values))]
    for name in names:
        data[name] = [1.0, 2.0, 3.0, 5.0]
    tests = {n: (lambda _, p=p: p) for n, p in zip(names, values, strict=True)}
    table = ts.summary(data, names, by="arm").stats("mean").p_values(tests, **more)
    return [table.cell(name, "p") for name in names]


# ---- .p_values(stars=)


def test_the_raw_p_value_decides_and_not_the_printed_one() -> None:
    assert with_p(0.0499, 0.05, 0.0501, stars=True) == ["0.050*", "0.050", "0.050"]
    assert with_p(0.00999, 0.01, 0.00099, 0.001, stars=True) == [
        "0.010**", "0.010*", "<0.001***", "0.001**",
    ]  # fmt: skip


def test_own_limits_give_one_star_each_in_any_order() -> None:
    found = with_p(0.2, 0.09, 0.04, 0.0001, stars=[0.01, 0.1, 0.05])
    assert found == ["0.200", "0.090*", "0.040**", "<0.001***"]
    table = sizes().p_values(stars=[0.01, 0.1, 0.05])
    assert table.notes[-2] == "* p < 0.1, ** p < 0.05, *** p < 0.01."
    assert sizes().p_values(stars=(0.05,)).notes[-2] == "* p < 0.05."


def test_there_are_no_stars_until_somebody_asks() -> None:
    for table in (sizes().p_values(), sizes().p_values(stars=False)):
        assert "*" not in str(table)


def test_one_note_explains_the_stars() -> None:
    table = sizes().compare("Adelie").p_values(stars=True)
    assert table.notes.count(NOTE) == 1
    assert table.notes[-2] == NOTE


def test_numbers_keep_the_p_value_and_get_no_row_for_stars() -> None:
    plain, starred = sizes().p_values(), sizes().p_values(stars=True)
    columns = ["statistic", "value"]
    assert starred.numbers[columns].equals(plain.numbers[columns])


def test_stars_follow_the_corrected_p_value() -> None:
    table = sizes().compare("all pairs")
    holm = table.p_values(correct_for="bonferroni", family="all", stars=True)
    rows = holm.tables["tests"]
    raw = stats.ttest_ind(
        *(PENGUINS.query("species == @k")["bill_length"].dropna()
          for k in ("Gentoo", "Chinstrap")), equal_var=False,
    ).pvalue  # fmt: skip
    one = rows[(rows["column"] == "bill_length") & (rows["group"] == "Gentoo")]
    one = one[one["reference"] == "Chinstrap"].iloc[0]
    assert one["p_value"] == pytest.approx(raw, rel=1e-9)
    assert 0.001 < raw < 0.01 < 6 * raw < 0.05
    key = next(c for c in holm.frame.columns if c == "p, Gentoo and Chinstrap")
    assert holm.cell("Bill", key).endswith("*")
    assert not holm.cell("Bill", key).endswith("**")
    assert table.p_values(stars=True).cell("Bill", key).endswith("**")


def test_a_value_that_cannot_be_calculated_has_no_stars() -> None:
    assert with_p(float("nan"), stars=True) == ["NE"]


def test_stars_stand_in_subgroups_and_below_too() -> None:
    table = shares().compare("Men", place="below").p_values(stars=True)
    p = stats.chi2_contingency(
        pd.crosstab(LUNG["sex"], LUNG["died"]), correction=False
    ).pvalue
    assert p < 0.001
    assert table.cell("Died > p-value", "Women") == "<0.001***"
    one = ts.summary(LUNG, flags={"Died": {"died": 1}}, by="sex")
    parts = one.compare("Men").p_values(stars=True).subgroups("ecog")
    assert parts.cell("All subjects", "p, Women and Men") == "<0.001***"
    assert parts.notes[-2] == NOTE


@pytest.mark.parametrize(
    "wrong", [0.05, "yes", [], [5], [0.05, 0.05], [0, 0.1], [None]]
)
def test_wrong_limits_stop(wrong: Any) -> None:
    with pytest.raises(ts.InputError, match=r"stars=.*\[0\.05, 0\.01, 0\.001\]"):
        sizes().p_values(stars=wrong)


# ---- {stars} in a cell


def test_a_model_has_the_stars_of_r() -> None:
    # R: summary(lm(birth_weight ~ smokes + race + age)), Pr(>|t|) of smokes is
    # 0.0086667, 0.00011909 and 0.00014873; of race Black 0.0036873 and 0.0049734
    cells = [births(n).stats("difference (se){stars}").cell("yes") for n in (1, 2, 3)]
    assert cells == ["-283.8 (106.97)**", "-428.7 (109.04)***", "-426.1 (109.99)***"]
    table = births().stats("difference (se){stars}")
    assert table.cell("Black") == "-444.1 (156.19)**"
    assert "*" not in table.cell("Age")
    assert table.cell("White") == "reference"
    assert table.notes[-2] == NOTE
    found = table.numbers[table.numbers["statistic"] == "p"]
    assert found["value"].iloc[0] == pytest.approx(1.487312e-04, rel=1e-6)
    assert "stars" not in {*table.numbers["statistic"]}
    assert [c for c in table.frame.columns if "stars" in c.lower()] == []


def test_stars_go_with_digits_in_braces_and_behind_p() -> None:
    table = births(1).stats(["{difference:.0f} [{se:.0f}]{stars}", "p{stars}"])
    assert table.cell("yes", "Difference [SE]") == "-284 [107]**"
    assert table.cell("yes", "p") == "0.009**"


def test_p_values_of_a_model_puts_stars_behind_every_p() -> None:
    table = births().p_values(stars=[0.01, 0.001])
    assert table.cell("yes", "p") == "<0.001**"
    assert table.cell("Race", "Overall p").endswith("**")
    assert table.notes[-2] == "* p < 0.01, ** p < 0.001."
    assert "*" not in str(births().p_values())


def test_combined_models_have_one_note() -> None:
    parts = {f"M{n}": births(n).stats("difference (se){stars}") for n in (1, 2, 3)}
    table = ts.combine(parts, beside=True)
    assert table.notes.count(NOTE) == 1
    assert sum("p < 0.05" in note for note in table.notes) == 1


def test_a_difference_has_the_stars_of_its_p_value() -> None:
    table = sizes().compare("Adelie", "difference{stars}")
    p = sizes().compare("Adelie").p_values(stars=True)
    for group in ("Chinstrap", "Gentoo"):
        for name in ("Bill", "Mass"):
            key = next(c for c in table.frame.columns if c.startswith(f"{group} minus"))
            want = re.sub("[^*]", "", p.cell(name, f"p, {group} and Adelie"))
            assert re.sub("[^*]", "", table.cell(name, key)) == want
    mass = PENGUINS.dropna(subset="body_mass").groupby("species")["body_mass"]
    raw = stats.ttest_ind(
        mass.get_group("Chinstrap"), mass.get_group("Adelie"), equal_var=False
    ).pvalue
    assert raw > 0.05
    assert not table.cell("Mass", "Chinstrap minus Adelie, difference").endswith("*")
    assert "p-value: Welch t test." in table.notes
    assert not [c for c in table.frame.columns if c.startswith("p")]
    found = table.numbers.query("statistic == 'p' and column == 'body_mass'")
    assert found["value"].iloc[0] == pytest.approx(raw, rel=1e-9)


def test_stars_of_a_difference_follow_the_test_that_is_written_later() -> None:
    died = [1] * 6 + [0] * 14 + [1] * 13 + [0] * 7
    small = pd.DataFrame({"sex": ["Women"] * 20 + ["Men"] * 20, "died": died})
    table = ts.summary(small, flags={"Died": {"died": 1}}, by="sex")
    counts = pd.crosstab(small["sex"], small["died"])
    chi, exact = (
        stats.chi2_contingency(counts, correction=False).pvalue,
        stats.fisher_exact(counts).pvalue,
    )
    assert chi < 0.05 < exact
    asked = table.compare("Men", "risk ratio (ci){stars}")
    key = asked.frame.columns[-1]
    assert asked.cell("Died", key).endswith("*")
    assert not asked.p_values("fisher").cell("Died", key).endswith("*")


def test_stars_of_a_difference_follow_the_corrected_p_value() -> None:
    table = sizes().compare("all pairs", "difference{stars}")
    fixed = table.p_values(correct_for="bonferroni", family="all")
    key = "Gentoo minus Chinstrap, difference"
    assert re.sub("[^*]", "", table.cell("Bill", key)) == "**"
    assert re.sub("[^*]", "", fixed.cell("Bill", key)) == "*"


def test_every_level_of_a_category_has_its_own_stars() -> None:
    data = LUNG.assign(ecog="ECOG " + LUNG["ecog"].astype("Int64").astype(str))
    table = ts.summary(data, "ecog", by="sex").compare("Men", "difference{stars}")
    for level in ("ECOG 0", "ECOG 1", "ECOG 2"):
        counts = pd.crosstab(data["sex"], data["ecog"] == level)
        p = stats.chi2_contingency(counts, correction=False).pvalue
        cell = table.cell(level, table.frame.columns[-1])
        assert cell.count("*") == sum(p < x for x in (0.05, 0.01, 0.001)), level


def test_an_adjusted_difference_has_the_p_value_of_its_model() -> None:
    table = ts.summary(BIRTHS, {"birth_weight": "Weight"}, by="smokes")
    table = table.stats("mean (sd)").compare(
        "no", "difference{stars}", adjust=["race", "age"]
    )
    assert table.cell("Adjusted mean (SE)", table.frame.columns[-1]).endswith("***")


# ---- what stops


@pytest.mark.parametrize(
    ("make", "says"),
    [
        (lambda: sizes().stats("mean{stars}"), r"\.p_values\(stars=True\)"),
        (lambda: shares().stats(categories="n{stars}"), r"\.p_values\(stars=True\)"),
        (lambda: births().stats("{stars}"), "behind a number"),
        (lambda: births().stats("n{stars}"), "mixes"),
        (lambda: births().stats("difference{stars:.1f}"), "no digits"),
        (lambda: births().precision(stars=".1f"), "no decimals"),
        (
            lambda: sizes().compare("Adelie", "standardized difference{stars}"),
            "has no p-value",
        ),
        (
            lambda: ts.survival(LUNG, time="days", event={"died": 1}, by="sex").compare(
                "Men", "difference at 365{stars}"
            ),
            "has no p-value",
        ),
        (
            lambda: (
                ts.summary(LUNG, flags={"Died": {"died": 1}}, by="sex")
                .compare("Men", "difference{stars}")
                .subgroups("ecog")
            ),
            r"\.p_values\(stars=True\)",
        ),
    ],
)
def test_what_has_no_stars_says_so(make: Any, says: str) -> None:
    with pytest.raises(ts.InputError, match=says):
        make()


# ---- how it stands


def places(texts: list[str], sign: str) -> set[int]:
    return {t.index(sign) for t in texts if sign in t}


def test_numbers_stay_below_each_other_in_the_console() -> None:
    lines = str(births().stats("difference (se){stars}")).split("\n")
    rows = [x for x in lines if re.search(r"\d \(", x)]
    assert len({x.count("*") for x in rows}) > 1
    assert len(places(rows, ".")) == 1
    p = [x for x in str(with_stars_of_many()).split("\n") if "x" in x]
    assert len({re.search(r"(?<!\d)0\.", x).start() for x in p}) == 1


def with_stars_of_many() -> ts.Result:
    data = pd.DataFrame({"arm": ["A"] * 9 + ["B"] * 9})
    for i in range(4):
        data[f"x{i}"] = [*range(9), *(v + 2.0 * i for v in range(9))]
    return (
        ts.summary(data, [f"x{i}" for i in range(4)], by="arm")
        .stats("mean")
        .p_values(stars=True)
    )


@pytest.mark.parametrize("font", ["Arial", "Courier New", "Times New Roman"])
def test_all_numbers_of_a_cell_stay_below_each_other_on_a_page(font: str) -> None:
    from tabular_report._measure import em

    table = births().stats("difference (se){stars}").precision(se=".1f")
    report = tr.Report(table).page(font=font)
    cells = [c for c in cells_of(report, 1) if "(" in c]
    assert len({c.count("*") for c in cells}) > 1
    whole = max(em(c, font) for c in cells)
    points = {0: [], 1: []}
    for cell in cells:
        start = (whole - em(cell, font)) / 2
        for k, found in enumerate(re.finditer(r"\.", cell)):
            points[k].append(start + em(cell[: found.start()], font))
    for k in points:
        assert max(points[k]) - min(points[k]) < 300, (font, k, cells)


def cells_of(report: Any, column: int) -> list[str]:
    """The texts of a column of a report, as they print."""
    pages = report._whole()
    return [
        "".join(piece.text for piece in row.cells[column].text)
        for page in pages
        for row in page.body
    ]


def test_polars_gives_the_same() -> None:
    ours = sizes(pl.from_pandas(PENGUINS)).p_values(stars=True)
    assert str(ours) == str(sizes().p_values(stars=True))
    assert ours.frame["p"].to_list()[0].endswith("***")


@pytest.mark.parametrize("kind", ["pdf", "docx", "rtf", "html"])
def test_stars_go_into_every_file(kind: str, tmp_path: Path) -> None:
    path = tmp_path / f"t.{kind}"
    tr.Report(births().stats("difference (se){stars}")).save(path)
    assert path.stat().st_size > 1000


def test_great_tables_shows_the_stars() -> None:
    html = sizes().p_values(stars=True).gt().as_raw_html()
    assert "&lt;0.001***" in html
