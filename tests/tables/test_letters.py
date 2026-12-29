"""Letters behind the means of groups that do not differ, against R.

The letters are those of ``multcomp::cld`` and ``multcompView::multcompLetters`` for
``TukeyHSD(aov(y ~ group))`` and ``pairwise.t.test()``. "a" is at the largest mean.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd
import polars as pl
import pytest
import tabular_report as tr

import tabular_summary as ts
from tabular_summary.stat.multiple import shared_letters

DATA = Path(__file__).resolve().parents[2] / "docs/examples/data"
PENGUINS = pd.read_csv(DATA / "penguins.csv")
LUNG = pd.read_csv(DATA / "lung.csv")
BIRTHS = pd.read_csv(DATA / "births.csv")


def long(text: str) -> pd.DataFrame:
    rows = [line.split() for line in text.strip().splitlines()]
    return pd.DataFrame(
        [(name, float(v)) for name, *values in rows for v in values],
        columns=["group", "y"],
    )


PLANTS = long("""
ctrl 4.17 5.58 5.18 6.11 4.5 4.61 5.17 4.53 5.33 5.14
trt1 4.81 4.17 4.41 3.59 5.87 3.83 6.03 4.89 4.32 4.69
trt2 6.31 5.12 5.54 5.5 5.37 5.29 4.92 6.15 5.8 5.26
""")
"""PlantGrowth of R."""
CHICKS = long("""
casein 368 390 379 260 404 318 352 359 216 222 283 332
horsebean 179 160 136 227 217 168 108 124 143 140
linseed 309 229 181 141 260 203 148 169 213 257 244 271
meatmeal 325 257 303 315 380 153 263 242 206 344 258
soybean 243 230 248 327 329 250 193 271 316 267 199 171 158 248
sunflower 423 340 392 339 341 226 320 295 334 322 297 318
""")
"""chickwts of R."""
UNEQUAL = long("""
A 5.5 6.1
B 4.9 6.9 5.9 4.9 6 6.2 6.1 5.4 6.8 5.9 5.1 3.8
C 5.9 5
D 4.6 5.4 5.3 5.1 5.3 5.2 4.7 3 5.1 4.6 4.5 3.4
E 3.2 3.9 4.7
F 3.1 3.5 3.2 2.1 2.9 2.9 3.2 4.1 3.8 3.1 3 3.8
""")
"""Made up. A and D do not differ, but B, which lies between them, differs from D."""


def table(data: pd.DataFrame, what: Any = "mean (sd)", **more: Any) -> ts.Result:
    return ts.summary(data, {"y": "Y"}, by="group", **more).stats(what)


def letters(shown: ts.Result, label: str = "Y") -> dict[str, str]:
    keys = [
        c for c in shown.frame.columns if not c.startswith(("label", "indent", "p"))
    ]
    cells = {k: shown.cell(label, k) for k in keys}
    return {k: m[1] for k, c in cells.items() if (m := re.search(r" ([a-z]+)$", c))}


@pytest.mark.parametrize(
    ("data", "how", "want"),
    [
        (PLANTS, "tukey", "ctrl=ab trt1=b trt2=a"),
        (
            CHICKS, "tukey",
            "casein=a horsebean=c linseed=bc meatmeal=ab soybean=b sunflower=a",
        ),
        (
            CHICKS, "holm",
            "casein=a horsebean=c linseed=bc meatmeal=ab soybean=b sunflower=a",
        ),
        (
            CHICKS, "fdr",
            "casein=ab horsebean=e linseed=d meatmeal=bc soybean=cd sunflower=a",
        ),
        (UNEQUAL, "tukey", "A=ab B=a C=ab D=b E=bc F=c"),
    ],
    ids=["plants", "chicks", "chicks holm", "chicks fdr", "not neighbours"],
)  # fmt: skip
def test_letters_are_those_of_r(data: pd.DataFrame, how: str, want: str) -> None:
    found = letters(table(data).p_values("anova", letters=how))
    assert found == dict(one.split("=") for one in want.split())


def test_every_row_of_a_table_has_its_own_letters() -> None:
    names = {"bill_length": "a", "bill_depth": "b", "flipper_length": "c"}
    names |= {"body_mass": "d"}
    shown = (
        ts.summary(PENGUINS, names, by="species", missing=False)
        .stats("mean ± sd")
        .precision(sd="data+1")
        .p_values("anova", letters="tukey")
    )
    found = {k: "".join(letters(shown, k).values()) for k in names.values()}
    assert found == {"a": "cab", "b": "aab", "c": "cba", "d": "bba"}
    assert shown.cell("a", "Adelie") == "38.8 ± 2.66 c"
    assert shown.frame["Adelie"].iloc[0] == "38.8 ± 2.66 c"
    assert shown.cell("a", "p") == "<0.001"


def test_the_p_values_behind_the_letters_are_those_of_r() -> None:
    # TukeyHSD(aov(weight ~ group, PlantGrowth))
    want = {("trt1", "ctrl"): 0.390871144, ("trt2", "ctrl"): 0.197995991}
    want |= {("trt2", "trt1"): 0.012006424}
    rows = table(PLANTS).p_values(letters="tukey").tables["letters"]
    found = {
        frozenset((r["group"], r["reference"])): r["p_value"]
        for _, r in rows.iterrows()
    }
    for pair, p in want.items():
        assert found[frozenset(pair)] == pytest.approx(p, abs=1e-7)
    # pairwise.t.test(weight, feed, p.adjust.method = "holm")
    rows = table(CHICKS).p_values(letters="holm").tables["letters"]
    found = {
        frozenset((r["group"], r["reference"])): r["p_value"]
        for _, r in rows.iterrows()
    }
    for pair, p in {
        ("linseed", "casein"): 1.6426784e-04, ("soybean", "linseed"): 0.51766174,
        ("sunflower", "meatmeal"): 0.13217739,
    }.items():  # fmt: skip
        assert found[frozenset(pair)] == pytest.approx(p, rel=1e-6)


def test_groups_share_a_letter_exactly_if_they_do_not_differ() -> None:
    """For every pattern of differences between four groups, and few letters."""
    names = "wxyz"
    pairs = [frozenset(p) for p in ("wx", "wy", "wz", "xy", "xz", "yz")]
    for number in range(2**6):
        differ = {p for i, p in enumerate(pairs) if number >> i & 1}
        found = shared_letters(names, differ)
        for pair in pairs:
            a, b = pair
            assert bool({*found[a]} & {*found[b]}) == (pair not in differ), differ
        assert found["w"].startswith("a")
        used = sorted({*"".join(found.values())})
        assert used == list("abcd"[: len(used)])
        for letter in used:  # none could be left out or belongs to another one
            inside = {k for k in names if letter in found[k]}
            others = [{k for k in names if x in found[k]} for x in used if x != letter]
            assert not any(inside <= other for other in others)


def test_a_note_explains_the_letters() -> None:
    notes = table(PLANTS).p_values("anova", letters="tukey").notes
    assert notes[-2] == (
        "Letters: groups in a row that share a letter do not differ significantly in "
        "their means (Tukey test, 5% level)."
    )
    assert (
        "variance, Holm, 5% level)" in table(PLANTS).p_values(letters="holm").notes[-2]
    )


def test_only_the_mean_has_letters() -> None:
    shown = table(PLANTS, ["n", "mean (sd)", "median"]).p_values(letters="tukey")
    assert letters(shown, "Y > Mean (SD)") == {"ctrl": "ab", "trt1": "b", "trt2": "a"}
    assert not letters(shown, "Y > Median")
    assert not letters(shown, "Y > n")
    twice = table(PLANTS, ["mean (sd)", "mean (ci)"]).p_values(letters="tukey")
    assert letters(twice, "Y > Mean (SD)")
    assert not letters(twice, "Y > Mean (95% CI)")


def test_percentages_stay_without_letters() -> None:
    shown = ts.summary(PENGUINS, ["bill_length", "sex"], by="species").stats("mean")
    shown = shown.p_values(letters="tukey")
    assert not letters(shown, "Female")
    assert letters(shown, "bill_length")


def test_a_geometric_mean_has_letters_of_the_logarithms() -> None:
    import numpy as np

    logs = PLANTS.assign(y=np.log(PLANTS["y"]))
    found = table(PLANTS, "geometric mean").p_values(letters="tukey").tables["letters"]
    want = table(logs, "mean").p_values(letters="tukey").tables["letters"]
    assert list(found["p_value"]) == pytest.approx(list(want["p_value"]))


def test_a_group_without_values_and_the_total_have_no_letter() -> None:
    data = pd.concat([PLANTS, pd.DataFrame({"group": ["empty"], "y": [float("nan")]})])
    shown = table(data, total=True).p_values(letters="tukey")
    assert letters(shown) == {"ctrl": "ab", "trt1": "b", "trt2": "a"}


def test_a_column_with_a_rank_test_has_no_letters_and_says_so() -> None:
    names = {"bill_length": "Length", "bill_depth": "Depth"}
    shown = ts.summary(PENGUINS, names, by="species").stats("mean")
    shown = shown.p_values({"bill_depth": "kruskal-wallis"}, letters="tukey")
    assert letters(shown, "Length")
    assert not letters(shown, "Depth")
    assert "Depth: no letters, because its test does not compare means." in shown.notes


def test_equal_values_have_no_letters_and_say_so() -> None:
    data = PENGUINS.assign(same=1.0)
    names = {"bill_length": "Length", "same": "Same"}
    shown = ts.summary(data, names, by="species").stats("mean")
    shown = shown.p_values(letters="tukey")
    assert not letters(shown, "Same")
    assert "Same: no letters, because the differences cannot be tested." in shown.notes


@pytest.mark.parametrize(
    ("make", "says"),
    [
        (lambda: table(PLANTS).p_values(letters="tuky"), "must be one of 'tukey'"),
        (lambda: table(PLANTS).p_values(letters="dunnett"), "letters"),
        (lambda: table(PLANTS).p_values(letters=True), "letters"),
        (lambda: table(PLANTS, "median").p_values(letters="tukey"), "means"),
        (
            lambda: table(PLANTS).p_values("kruskal-wallis", letters="tukey"),
            "Kruskal-Wallis",
        ),
        (
            lambda: ts.summary(PENGUINS, "sex", by="species").p_values(letters="tukey"),
            "means",
        ),
        (
            lambda: (
                ts.summary(BIRTHS, "birth_weight", by="race")
                .stats("mean")
                .p_values(letters="tukey", adjust=["age"])
            ),
            "adjust=",
        ),
        (
            lambda: ts.survival(
                LUNG, time="days", event={"died": 1}, by="sex"
            ).p_values(letters="tukey"),
            "means",
        ),
        (
            lambda: ts.model(
                BIRTHS, kind="linear", value="birth_weight", predictors=["race"]
            ).p_values(letters="tukey"),
            "letters=",
        ),
    ],
)
def test_what_has_no_letters_says_so(make: Any, says: str) -> None:
    with pytest.raises(ts.InputError, match=says):
        make()


# ---- how it stands


@pytest.mark.parametrize("library", ["pandas", "polars"])
def test_letters_are_raised_on_a_page(library: str) -> None:
    data = PLANTS if library == "pandas" else pl.from_pandas(PLANTS)
    shown = table(data).p_values(letters="tukey")
    html = tr.Report(shown)._repr_html_()
    assert re.search(r"\)<sup[^>]*>ab</sup>", html)
    assert re.search(r"\)<sup>ab</sup>", shown.gt().as_raw_html())


@pytest.mark.parametrize("what", ["mean ± sd", ["n", "mean ± sd"]])
def test_raised_letters_do_not_widen_a_column(what: Any) -> None:
    data = PLANTS.assign(z=PLANTS["y"] * 100)
    shown = ts.summary(data, ["y", "z"], by="group").stats(what)

    def widest(one: ts.Result) -> int:
        rows = [row for page in tr.Report(one)._whole() for row in page.body]
        return max(len("".join(p.text for p in r.cells[1].text)) for r in rows)

    assert widest(shown.p_values(letters="tukey")) <= widest(shown) + len("ab") + 1


def test_marks_of_notes_are_no_letters_if_the_table_has_letters() -> None:
    def mark(shown: Any) -> str:
        """The mark behind the label of the first row."""
        report = tr.Report(shown).footnote("Dried.", rows=lambda df: df["label"] != "")
        return re.search(r"SD\)<sup[^>]*>(.+?)</sup>", report._repr_html_())[1]  # type: ignore[index]

    both = table(PLANTS).p_values(letters="tukey", stars=True)
    assert mark(table(PLANTS)) == "a"
    assert mark(table(PLANTS).p_values(letters="tukey")) == "*"
    assert mark(both) == "1"
    assert mark(ts.combine({"One": both, "Two": both})) == "1"


def test_numbers_with_letters_stay_below_each_other_in_the_console() -> None:
    names = {"bill_length": "one", "flipper_length": "two", "body_mass": "three"}
    shown = ts.summary(PENGUINS, names, by="species", missing=False)
    shown = shown.stats("mean (sd)").p_values(letters="tukey")
    lines = [x for x in str(shown).split("\n") if re.match("(one|two|three),", x)]
    lines = [x for x in lines if "missing in" not in x]  # the note names them too
    first = [re.search(r"\d\.", x).end() for x in lines]  # type: ignore[union-attr]
    assert len({*first}) == 1


@pytest.mark.parametrize("kind", ["pdf", "docx", "rtf"])
def test_letters_go_into_every_file(kind: str, tmp_path: Path) -> None:
    path = tmp_path / f"t.{kind}"
    tr.Report(table(PLANTS).p_values(letters="tukey")).save(path)
    assert path.stat().st_size > 1000
