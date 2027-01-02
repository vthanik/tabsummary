"""Heat map: each cell against pandas, its color, and every text around the cells."""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts
from PIL import Image
from reference import HOME, expected, same

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._colors import brightness
from tabsummary.plot._measure import plain

ARMS = ["Placebo", "Low dose", "High dose"]
DATA = Path(__file__).parents[2] / "validation" / "data"
LONG = "Xanomeline High Dose with a very long name, twice a day before the meals"


def read(name):
    return pd.read_csv(DATA / f"plot_{name}.csv")


LABS, PEOPLE = read("labs"), read("people")
SUBJECTS = ts.subject_data(PEOPLE, id="id", by="group", levels={"group": ARMS})
SIGNED = pd.DataFrame({"r": list("abcde"), "v": [-10.0, -5, 0, 10, 40], "c": 1})


def signed(**more):
    return ts.plot.heatmap(SIGNED, "v", rows="r", columns="c", **more)


def good(plot):
    """Every page is whole, and no color hides its number."""
    pages = [p._layout_of() for p in plot._pages()]
    for page in pages:
        assert faults(page) == []
        for text in page.texts:
            if text.part == "data_labels":
                under = page.shade(number(plain(text.line)))
                a, b = brightness(under), brightness(text.font.color)
                least = 3.4 if b > a else 5.9
                assert (max(a, b) + 0.05) / (min(a, b) + 0.05) >= least
    return pages


def number(text):
    return float(text.replace("\N{MINUS SIGN}", "-"))


def printed(page, panel=0):
    """The number in each cell, by row and column."""
    plot, out = page.plots[panel], {}
    for text in page.texts:
        if text.part != "data_labels":
            continue
        # The middle of the text, not its first letter.
        x, y = text.corners.mean(axis=0)
        x, y = (x - plot.left) / plot.wide, (plot.bottom + plot.high - y) / plot.high
        if 0 < x < 1 and 0 < y < 1:
            size = len(plot.y.axis.names), len(plot.x.axis.names)
            out[int(y * size[0]), int(x * size[1])] = plain(text.line)
    return out


def heads(plot, panel=0):
    return list(plot._layout_of().plots[panel].x.texts)


# ---- the numbers


@pytest.mark.parametrize("stat", ["mean", "median"])
@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_the_cells_are_those_of_pandas(stat, engine):
    data = LABS[LABS["week"] > 0]
    table = data if engine == "pandas" else pl.from_pandas(data)
    plot = SUBJECTS.plot.heatmap(
        table, "change", rows="week", columns="test", stat=stat
    )
    want = data.pivot_table(index="week", columns="test", values="change", aggfunc=stat)
    seen = printed(good(plot)[0])
    assert len(seen) == want.size
    for (i, j), text in seen.items():
        assert number(text) == pytest.approx(want.iloc[i, j], abs=0.0051)
    assert isinstance(
        plot.numbers, pd.DataFrame if engine == "pandas" else pl.DataFrame
    )
    have = plot.numbers if engine == "pandas" else plot.numbers.to_pandas()
    assert [*have.columns] == ["panel", "row", "column", "value", "n"]
    np.testing.assert_allclose(have["value"], want.to_numpy().ravel())
    assert have["n"].sum() == data["change"].notna().sum()
    assert set(plot.results["statistic"]) == {stat}


def test_groups_are_the_columns_and_panels_stand_beside_each_other():
    data = LABS[LABS["week"].isin([2, 8])]
    plot = SUBJECTS.plot.heatmap(data, "change", rows="week", panels="test", total=True)
    page = good(plot)[0]
    for p, (_, one) in enumerate(data.groupby("test")):
        want = one.pivot_table(index="week", columns="group", values="change")[ARMS]
        want["Total"] = one.groupby("week")["change"].mean()
        have = printed(page, p)
        have = [number(have[i, j]) for i, j in np.ndindex(2, 4)]
        np.testing.assert_allclose(have, want.to_numpy().ravel(), atol=0.051)
    assert len({p.bottom for p in page.plots}) == 1


def test_percents_of_subjects():
    events = read("effects")
    plot = SUBJECTS.plot.heatmap(events, "class", at_least=3)
    size = PEOPLE.groupby("group").size()[ARMS]
    want = events.groupby(["class", "group"])["id"].nunique().unstack(fill_value=0)
    want = want[(want >= 3).any(axis=1)][ARMS]
    have = plot.numbers.pivot(index="row", columns="column", values="value")
    np.testing.assert_allclose(have.loc[want.index, ARMS], 100 * want / size)
    good(plot)
    assert heads(plot) == [f"{a}\n(n = {size[a]})" for a in ARMS]
    rows = plot._layout_of().plots[0].y.axis.names
    assert want.loc[[*rows]].sum(axis=1).is_monotonic_decreasing


def test_percents_in_panels_are_those_of_the_subjects_there():
    events = read("effects")
    everything = events.merge(PEOPLE[["id", "sex"]], on="id")
    plot = SUBJECTS.plot.heatmap(events, "class", at_least="25%", panels="sex")
    size = PEOPLE.groupby(["sex", "group"]).size()
    have = plot.numbers.set_index(["panel", "row", "column"])
    frequent = have["value"].groupby(level=[0, 1]).max().unstack(0)
    # Some class is frequent in one panel only. It has its numbers in the other too.
    assert (frequent.min(axis=1) < 25).any() and (frequent.max(axis=1) >= 25).all()
    count = everything.groupby(["sex", "class", "group"])["id"].nunique()
    for sex, row, arm in have.index:
        n = count.get((sex, row, arm), 0)
        assert have.loc[(sex, row, arm), "n"] == n
        want = 100 * n / size[sex, arm]
        assert have.loc[(sex, row, arm), "value"] == pytest.approx(want)
    assert len(have) == 2 * plot.numbers["row"].nunique() * len(ARMS)
    for p, sex in enumerate(["F", "M"]):
        assert plot._layout_of().plots[p].panel.name == sex
        assert heads(plot, p) == [f"{a}\n(n = {size[sex, a]})" for a in ARMS]
    good(plot)


def test_an_event_that_nobody_had_in_a_panel_is_0():
    people = pd.DataFrame(
        {"id": range(8), "sex": list("FFFFMMMM"), "arm": ["A", "A", "B", "B"] * 2}
    )
    events = pd.DataFrame({"id": [0, 2, 4], "what": ["x", "x", "y"]})
    said = {"id": "id", "by": "arm", "subject_data": people, "panels": "sex"}
    plot = ts.plot.heatmap(events, "what", **said)
    have = plot.numbers.set_index(["panel", "row", "column"])["value"]
    assert have["F", "y", "A"] == have["M", "x", "B"] == 0
    assert have["F", "x", "A"] == have["M", "y", "A"] == 50
    # Without a subject there is no percent.
    only = people[(people["sex"] == "F") | (people["arm"] == "A")]
    plot = ts.plot.heatmap(events, "what", **{**said, "subject_data": only})
    have = plot.numbers.set_index(["panel", "row", "column"])["value"]
    assert np.isnan(have["M", "y", "B"]) and have["M", "x", "A"] == 0


# ---- correlations


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_correlations(method):
    rng = np.random.default_rng(1)
    data = pd.DataFrame(rng.normal(size=(40, 4)), columns=list("abcd"))
    data["b"] += data["a"]
    data["c"] -= 2 * data["a"]
    data.loc[3, "a"] = np.nan
    plot = ts.plot.heatmap(
        data, list("abcd"), one_row_per_subject=True, correlation=method
    )
    want = data.corr(method).to_numpy()
    seen = printed(good(plot)[0])
    assert set(seen) == {(i, j) for i in range(4) for j in range(i + 1)}
    for (i, j), text in seen.items():
        assert number(text) == round(want[i, j], 2)
    assert "39 to 40 pairs of values per cell" in plot.notes[0]
    assert set(plot.results["method"]) == {method}


MEN = pd.read_csv(HOME / "sas/examples/corr_fitness/data.csv")
P = ["p_value", "conf_low", "conf_high"]


def test_correlations_have_a_p_value_and_an_interval_as_in_r():
    names = [*MEN.columns]
    drawn = ts.plot.heatmap(MEN, names, one_row_per_subject=True).numbers.set_index(
        ["column", "row"]
    )
    assert [*drawn.columns] == ["panel", "value", "n", *P]
    for i, one in enumerate(names):
        assert drawn.loc[(one, one), P].isna().all()
        for two in names[i + 1 :]:
            want = expected("fuller", f"correlation {one} {two}")
            for name, value in want.items():
                same(drawn.loc[(one, two), name], value, f"{one} {two} {name}")


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_correlations_have_the_p_value_that_sas_printed(method):
    printed = pd.read_csv(HOME / "sas/examples/corr_fitness/expected.csv")
    printed = printed.set_index("element")["value"]
    drawn = ts.plot.heatmap(MEN, ["weight", "oxygen", "runtime"], correlation=method)
    drawn = drawn.numbers.set_index(["column", "row"])
    pairs = [("weight", "oxygen"), ("weight", "runtime"), ("oxygen", "runtime")]
    for one, two in pairs:
        want, p = printed[f"{method} {one} {two} p"], drawn.loc[(one, two), "p_value"]
        assert p < 0.0001 if want == "<.0001" else f"{p:.4f}" == want
        found = ts.stat.correlation(MEN[one], MEN[two], method)
        for name in ("conf_low", "conf_high"):
            assert drawn.loc[(one, two), name] == pytest.approx(getattr(found, name))


# ---- the colors


def redness(color):
    red, blue = int(color[1:3], 16), int(color[5:7], 16)
    return red - blue


def test_colors_follow_the_numbers():
    shade = signed()._layout_of().shade
    found = [redness(shade(v)) for v in SIGNED["v"]]
    assert found == sorted(found) and found[2] == 0
    white = lambda color: brightness(color)  # noqa: E731
    percents = SUBJECTS.plot.heatmap(read("effects"), "class")._layout_of().shade
    steps = [white(percents(v)) for v in (0, 10, 20, 30)]
    assert steps == sorted(steps, reverse=True)


@pytest.mark.parametrize("limits", [(-10, 40), (-40, 10), (-25, 25), (-10, None)])
def test_the_same_distance_from_0_is_equally_strong_on_both_sides(limits):
    """``limits=(-10, 40)`` gave -10 the color of +40, only in the other hue."""
    page = signed().colorbar(limits=limits)._layout_of()
    low, high = (brightness(page.shade(v)) for v in (-10, 10))
    ends = [b for b in (limits[0], limits[1] or 40) if abs(b) > 10]
    assert low == pytest.approx(high, abs=0.06)
    for end in ends:
        assert brightness(page.shade(end)) < min(low, high) - 0.1


def test_the_picture_has_the_color_of_the_number():
    plot = signed().colorbar(limits=(-10, 40))
    page = plot._layout_of()
    image = Image.open(io.BytesIO(plot._bytes("png", 144))).convert("RGB")
    at = page.plots[0]
    for i, value in enumerate(SIGNED["v"]):
        x = at.left + 0.1 * at.wide
        y = page.height - (at.bottom + at.high * (1 - (i + 0.5) / 5))
        have = image.getpixel((round(2 * x), round(2 * y)))
        want = page.shade(value)
        assert have == pytest.approx(
            [int(want[k : k + 2], 16) for k in (1, 3, 5)], abs=2
        )


def test_a_value_beyond_the_limits_has_the_color_of_the_end_and_a_note():
    plot = signed().colorbar(limits=(-5, 5))
    page = plot._layout_of()
    assert page.shade(40) == page.shade(5) != page.shade(4)
    assert "40.0" in texts(page, "data_labels") or "40" in texts(page, "data_labels")
    assert "3 cells have a value beyond the ends of the color bar." in plot.notes
    assert not any("beyond" in n for n in signed().notes)


def test_numbers_on_dark_cells_are_white():
    data = pd.DataFrame({"row": list("abcde"), "y": [0.0, 20, 40, 60, 100]})
    page = ts.plot.heatmap(data, "y", rows="row").colorbar(limits=(0, 100))
    page = page._layout_of()
    colors = [t.font.color for t in page.texts if t.part == "data_labels"]
    assert colors == ["#000000"] * 3 + ["#FFFFFF"] * 2


# ---- the color bar


def bar(plot):
    page = plot._layout_of()
    boxes = [b for b in page.boxes if b.part == "colorbar"]
    left, low = min(b.x for b in boxes), min(b.y for b in boxes)
    right, high = max(b.x + b.w for b in boxes), max(b.y + b.h for b in boxes)
    return page, (left, low, right, high)


@pytest.mark.parametrize("loc", ["bottom", "top", "left", "right"])
def test_the_color_bar_has_four_places(loc):
    page, (left, low, right, high) = bar(signed().colorbar(loc))
    plot = page.plots[0]
    assert {
        "bottom": high < plot.bottom,
        "top": low > plot.bottom + plot.high,
        "left": right < plot.left,
        "right": left > plot.left + plot.wide,
    }[loc]
    assert (right - left > high - low) == (loc in ("bottom", "top"))
    assert faults(page) == []


def test_the_words_of_the_color_bar():
    plot = signed().colorbar(
        label="Change (%)", limits=(None, 60), ticks="every 30", fontsize=6,
        colors=["navy", "white", "darkgreen"],
    )  # fmt: skip
    page = plot._layout_of()
    assert set(texts(page, "colorbar")) == {
        "Change (%)", "\N{MINUS SIGN}30", "0", "30", "60",
    }  # fmt: skip
    assert page.shade(60) == "#006400" and page.shade(0) == "#FFFFFF"
    assert {t.font.size for t in page.texts if t.part == "colorbar"} == {6}
    two = signed().colorbar(colors=["white", "black"])._layout_of().shade
    assert brightness(two(-10)) > brightness(two(0)) > brightness(two(40))


def test_a_hidden_color_bar_leaves_the_colors_and_says_what_they_show():
    page = signed().colorbar(visible=False)._layout_of()
    assert texts(page, "colorbar") == [] and redness(page.shade(40)) > 50
    assert page.notes[-1] == "Cells = v."
    assert "Cells = v." not in signed().notes
    assert "Cells = v." in signed().colorbar(label="").notes


@pytest.mark.parametrize(
    ("said", "text"),
    [
        ({"limits": 30}, r"limits= are two numbers, \(0, 50\)"),
        ({"limits": (5, 1)}, "smaller number first"),
        ({"limits": (100, None)}, "nothing of the colors"),
        ({"limits": ("a", 1)}, "two numbers"),
        ({"colors": "red"}, "two colors"),
        ({"colors": ["red", "gren"]}, "not a color"),
        ({"ticks": [500]}, "none of these lies on the color bar"),
        ({"ticks": "ten"}, "every"),
        ({"loc": "below"}, "'bottom'"),
    ],
)
def test_a_wrong_word_of_the_color_bar_says_what_to_write(said, text):
    with pytest.raises(InputError, match=text):
        signed().colorbar(**said)


def test_the_color_of_the_cells_is_that_of_the_color_bar():
    with pytest.raises(InputError, match=r"colorbar\(colors=\["):
        signed().cells(color="red")
    page = signed().cells(linewidth=3)._layout_of()
    assert faults(page) == []


def test_a_figure_without_colored_numbers_has_no_color_bar():
    plot = ts.plot.boxplot(PEOPLE.assign(x=range(len(PEOPLE))), "x", by="group")
    with pytest.raises(InputError, match="has no colorbar"):
        plot.colorbar(label="x")


# ---- the names above the cells


def test_the_names_of_the_columns_stand_above():
    data = LABS[LABS["week"] > 0]
    plot = ts.plot.heatmap(
        data, "change", rows="test", columns="week", labels={"week": "Week"}
    )
    for one in (plot, plot.x_axis(rotation=90), plot.x_axis(rotation=45)):
        page = good(one)[0]
        top = page.plots[0].bottom + page.plots[0].high
        above = [t for t in page.texts if t.axis == "x"]
        assert len(above) == 1 + data["week"].nunique()
        assert all(t.corners[:, 1].min() >= top for t in above)
        label = next(t for t in above if plain(t.line) == "Week")
        assert label.y > max(t.corners[:, 1].max() for t in above if t is not label) - 1


def test_panels_in_two_rows_name_the_columns_once_if_they_are_the_same():
    data = LABS[LABS["week"] > 0].assign(kind=lambda d: pd.factorize(d["id"])[0] % 4)
    plot = ts.plot.heatmap(data, "change", rows="test", columns="week", panels="kind")
    page = good(plot.layout(columns=2))[0]
    assert [p.x_shown for p in page.plots] == [True, True, False, False]
    # With other numbers of subjects, each panel has its own names.
    plot = ts.plot.heatmap(
        read("effects"), "class", id="id", by="group", subject_data=PEOPLE, panels="sex"
    )
    page = good(plot.layout(columns=1))[0]
    assert [p.x_shown for p in page.plots] == [True, True]


# ---- what is said


def test_empty_cells_and_notes():
    data = pd.DataFrame(
        {"id": [1, 1, 2], "r": ["a", "a", "b"], "c": ["x", "x", "y"], "v": [1, 3, None]}
    )
    plot = ts.plot.heatmap(data, "v", rows="r", columns="c", id="id")
    assert printed(plot._layout_of()) == {(0, 0): "2.00"}
    assert "Mean v" in texts(plot._layout_of(), "colorbar")
    assert plot.notes == (
        "Excluded: 1 subject with missing v.",
        "Some subjects have more than one value in a cell. All values are included.",
        "Empty cell = no value.",
    )


def test_the_color_bar_has_the_words_of_the_figure():
    data = pd.DataFrame({"id": range(6), "arm": list("AB") * 3, "y": range(6)})
    labels = {"y": "Change from Start"}
    plot = ts.plot.heatmap(data, "y", rows="arm", id="id", labels=labels)
    assert "Mean change from start" in texts(plot._layout_of(), "colorbar")
    events = pd.DataFrame({"id": [1, 1, 2], "term": ["Cough", "Cough", "Rash"]})
    plot = ts.plot.heatmap(
        events, "term", id="id", subject_data=pd.DataFrame({"id": [1, 2]})
    )
    assert "Subjects (%)" in texts(plot._layout_of(), "colorbar")
    assert plot.notes == ()


def test_pages():
    data = pd.DataFrame({"r": range(95), "v": np.arange(95.0)})
    plot = ts.plot.heatmap(data, "v", rows="r", per_page=40)
    pages = good(plot)
    assert [len(p.plots[0].y.axis.names) for p in pages] == [40, 40, 15]
    # The same number has the same color in every picture.
    assert len({p.shade(47) for p in pages}) == 1
    assert [*plot.numbers["value"]] == [*data["v"]]
    for wrong in (0, 2.5, "all"):
        with pytest.raises(InputError, match="per_page="):
            ts.plot.heatmap(data, "v", rows="r", per_page=wrong)


def test_many_rows_are_readable_in_a_report(tmp_path):
    """The table of the report takes room from the picture, and nothing gets lost."""
    import tabreport as tr

    rng = np.random.default_rng(8)
    people = pd.DataFrame(
        {"id": range(90), "arm": [f"Dose {i % 4}" for i in range(90)]}
    )
    events = pd.DataFrame(
        [(i, f"Side effect {k}") for i in range(90) for k in range(45)
         if rng.random() < 0.3], columns=["id", "term"],
    )  # fmt: skip
    plot = ts.subject_data(people, id="id", by="arm").plot.heatmap(events, "term")
    assert [len(p.plots[0].y.axis.names) for p in good(plot)] == [15, 15, 15]
    report = tr.Report(plot).title("Figure 14.3.1", "A title", "Safety")
    for i in range(5):
        report = report.add_footnote(f"Note {i}: how the numbers were made.")
    report.page(orientation="landscape", fontsize=9).save(tmp_path / "one.pdf")


# ---- odd data


@pytest.mark.parametrize("columns", [1, 8, 12, 40])
def test_many_columns_and_long_names(columns):
    name = LONG if columns < 40 else ""
    many = [(f"Row {i} {name}", f"Visit {j}", i * j * 1.5) for i in range(5)
            for j in range(columns)]  # fmt: skip
    data = pd.DataFrame(many, columns=["r", "c", "v"])
    plot = ts.plot.heatmap(data, "v", rows="r", columns="c")
    good(plot)
    assert any("too small to show their numbers" in t for t in plot.notes) == (
        columns == 40
    )
    if columns < 12:
        good(plot.layout(width=3.5))
    good(plot.font(fontsize=5))


@pytest.mark.parametrize("size", [5, 12])
def test_small_and_large_letters_in_a_small_figure(size):
    plot = SUBJECTS.plot.heatmap(read("effects"), "class", at_least="25%")
    good(plot.font(fontsize=size))
    good(plot.font(fontsize=min(size, 9)).layout(width="89mm"))


def test_odd_data():
    data = pd.DataFrame({"id": [1], "arm": ["A"], "x": [3.0], "y": [None]})
    good(ts.plot.heatmap(data, "x", rows="arm"))
    equal = pd.DataFrame({"arm": list("ABC"), "x": [0.0, 0.0, 0.0], "y": 5.0})
    good(ts.plot.heatmap(equal, "x", rows="arm"))
    good(ts.plot.heatmap(equal, "y", rows="arm"))
    good(ts.plot.heatmap(equal, ["x", "y"]))
    dates = pd.DataFrame(
        {"day": pd.to_datetime(["2024-01-31", "2024-02-29"]), "x": [1.0, 2.0]}
    )
    good(ts.plot.heatmap(dates, "x", rows="day"))


def test_nothing_to_draw():
    none = pd.DataFrame({"arm": ["A", "B"], "x": [np.nan, np.nan]})
    page = ts.plot.heatmap(none, "x", rows="arm")._layout_of()
    assert faults(page) == [] and texts(page, "data_labels") == []
    data = pd.DataFrame({"arm": ["A", "B"], "x": [1.0, 2.0]})
    with pytest.raises(InputError, match="arm never holds 'Nobody'"):
        ts.plot.heatmap(data, "x", rows="arm", where={"arm": "Nobody"})
    with pytest.raises(InputError, match="no rows are left"):
        ts.plot.heatmap(data, "x", rows="arm", where={"arm": "A", "x": 2.0})


# ---- mistakes

FEW = pd.DataFrame({"id": range(6), "arm": list("AB") * 3, "x": range(6), "y": 2.0})


@pytest.mark.parametrize(
    ("value", "more", "say"),
    [
        ("y", {"columns": "arm"}, "needs rows="),
        ("y", {"rows": "arm", "stat": "max"}, "stat="),
        (["x"], {}, "two or more different variables"),
        ("y", {"rows": "arm", "sort": "alphabetical"}, "sort= is for percents"),
        ("y", {"rows": "arm", "at_least": 2}, "at_least= is for percents"),
        ("y", {"rows": "arm", "correlation": "kendall"}, "correlation= needs a list"),
        ("arm", {"stat": "median"}, "stat= needs rows="),
        ("arm", {"correlation": "pearson"}, "correlation= needs a list"),
        (["x", "y"], {"stat": "mean"}, "Leave stat= out"),
        (["x", "y"], {"rows": "arm"}, "Leave rows= out"),
        (["x", "y"], {"columns": "arm"}, "Leave columns= out"),
        (["x", "y"], {"sort": "alphabetical"}, "Leave sort= out"),
        (["x", "y"], {"at_least": 2}, "Leave at_least= out"),
    ],
)
def test_a_wrong_word_says_what_to_write(value, more, say):
    with pytest.raises(InputError, match=say):
        ts.plot.heatmap(FEW, value, id="id", **more)


def test_events_need_all_subjects():
    with pytest.raises(InputError, match="subject_data="):
        ts.plot.heatmap(pd.DataFrame({"id": [1, 1], "e": "A"}), "e", id="id")
