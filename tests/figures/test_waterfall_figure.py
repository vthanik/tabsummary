"""Waterfall plot: each bar is compared with pandas, and what the figure promises."""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._colors import RESPONSES, brightness
from tabsummary.plot._paint import marker_look

DATA = Path(__file__).parents[2] / "docs" / "examples" / "data"
ADSL = pd.read_csv(DATA / "cancer_adsl.csv")
ADTR = pd.read_csv(DATA / "cancer_adtr.csv")
ADRS = pd.read_csv(DATA / "cancer_adrs.csv")
ITT = ADSL[ADSL["ITTFL"] == "Y"]
STAGE3 = ITT[(ITT["STAGE"] == "III") & (ITT["TRT01P"] == "New drug")]
SIX = pd.DataFrame(
    {
        "id": list("abcdef"), "change": [138.4, 25, 4, -12, -40, -100],
        "arm": list("xyxyxy"), "resp": ["PD", "PD", "SD", "SD", "PR", "CR"],
    }
)  # fmt: skip


def draw(data=SIX, y="change", **more):
    return ts.plot.waterfall(data, y, **{"id": "id", **more})


def trial(**more):
    only = {"ITTFL": "Y", "STAGE": "III", "TRT01P": "New drug"}
    people = ts.subject_data(ADSL, id="USUBJID", by="TRT01P", where=only)
    return people.plot.waterfall("BESTCHG", **{"color": "BOR", **more})


def marks(plot, part="bars", panel=0):
    return [m for m in plot._layout_of().plots[panel].marks if m.part == part]


def bars(plot, panel=0):
    """The height of every bar and its group, from left to right."""
    found = [
        (float(x), float(y2), m.group)
        for m in marks(plot, "bars", panel)
        for x, y2 in zip(m.x, m.y2, strict=True)
    ]
    return [(y, g) for _, y, g in sorted(found)]


def colors(plot, panel=0):
    looks = plot._looks()
    return {
        m.group: looks.look(m.part, m.group, own=m.own)["color"]
        for m in marks(plot, "bars", panel)
    }


def printed(plot, part=""):
    return texts(plot._layout_of(), part)


def legend(plot):
    return printed(plot, "legend")


def signs(plot, name, panel=0):
    """On the page: the middle of each symbol."""
    p = plot._layout_of().plots[panel]
    (m,) = [m for m in p.marks if m.part == "marks" and m.group == name]
    x, y = p.at(m.x, m.y)
    return list(zip(x.tolist(), y.tolist(), strict=True))


def beyond(plot, name):
    """How far each symbol stands from the end of its bar, for `SIX`."""
    p = plot._layout_of().plots[0]
    ends = p.at(0, SIX["change"].to_numpy())[1]
    found = sorted(signs(plot, name))
    return [(x, abs(y - end)) for (x, y), end in zip(found, ends, strict=True)]


def number(text):
    return float(text.replace("\N{MINUS SIGN}", "-"))


# ---- known faults of the old figure


@pytest.mark.parametrize("limits", [(10, None), (None, -10), (20, 100)])
def test_an_axis_without_0_would_cut_all_bars(limits):
    with pytest.raises(InputError, match="bars start at 0, so limits= must hold 0"):
        draw().y_axis(limits=limits)._layout_of()


def test_bars_have_no_log_axis():
    with pytest.raises(InputError, match="0, which has no place on a log axis"):
        draw().y_axis(scale="log")._layout_of()


@pytest.mark.parametrize("word", ["total", "pool", "per_page"])
def test_each_subject_has_one_bar_so_there_are_no_added_groups(word):
    with pytest.raises(InputError, match=word):
        draw(by="arm", **{word: True})


def test_a_joined_group_does_not_draw_a_subject_twice():
    both = {"x": "x", "y": "y", "Any": ["x", "y"]}
    people = ts.subject_data(SIX, id="id", by="arm", levels={"arm": both})
    plot = people.plot.waterfall("change")
    assert len(plot.numbers) == 6
    assert plot._spec.groups == ("x", "y")


def test_a_group_has_one_color_in_all_panels():
    # "x" has no bar in the first panel, "y" none in the second.
    data = SIX.assign(half=["1", "2", "2", "2", "1", "1"], g=list("yxxxzz"))
    plot = draw(data, by="g", panels="half")
    first, second = colors(plot, 0), colors(plot, 1)
    alone = colors(draw(data, by="g"))
    assert set(first) == {"y", "z"} and set(second) == {"x"}
    assert first | second == alone and len({*alone.values()}) == 3
    red = colors(plot.group("x", color="red"), 1)
    assert red == {"x": "red"}


# ---- the bars


@pytest.mark.parametrize("engine", [pd.DataFrame, pl.from_pandas])
def test_bars_are_the_values_from_high_to_low(engine):
    people = ts.subject_data(engine(ADSL), id="USUBJID", by="TRT01P")
    plot = people.plot.waterfall("BESTCHG", color="BOR")
    want = ADSL.dropna(subset="BESTCHG").sort_values(
        "BESTCHG", ascending=False, kind="stable"
    )
    got = bars(plot)
    assert [y for y, _ in got] == want["BESTCHG"].tolist()
    assert [g for _, g in got] == want["BOR"].tolist()
    assert isinstance(plot.numbers, type(engine(ADSL)))
    numbers = pd.DataFrame(plot.numbers.to_dict(as_series=False)) if (
        engine is not pd.DataFrame) else plot.numbers  # fmt: skip
    assert numbers["subject"].tolist() == want["USUBJID"].tolist()
    assert numbers["value"].tolist() == want["BESTCHG"].tolist()
    assert not faults(plot._layout_of())


def test_color_is_the_recorded_response_and_not_the_height():
    data = pd.DataFrame({"id": ["a", "b"], "change": [-60.0, -20], "r": ["PD", "PR"]})
    plot = draw(data, color="r")
    assert bars(plot) == [(-20, "PR"), (-60, "PD")]
    assert colors(plot) == {r: RESPONSES[r] for r in ("PR", "PD")}


def test_without_a_color_the_groups_are_shown_and_without_groups_nothing():
    assert set(colors(draw(by="arm"))) == {"x", "y"}
    plain = draw()
    assert len({*colors(plain).values()}) == 1 and not legend(plain)


def test_the_response_can_come_from_another_table():
    best = ADRS[ADRS["AVALC"].isin(["CR", "PR"])]
    said = {"data": ADRS, "value": "AVALC", "where": {"AVALC": ["CR", "PR"]}}
    plot = trial(color=said)
    want = STAGE3.dropna(subset="BESTCHG").merge(best, on="USUBJID", how="left")
    numbers = plot.numbers.set_index("subject")["group"]
    for subject, r in zip(want["USUBJID"], want["AVALC"], strict=True):
        assert numbers[subject] == ("Not recorded" if r != r else r)
    other = ADRS.rename(columns={"USUBJID": "no"})
    same = trial(color={**said, "data": other, "id": "no"})
    assert bars(same) == bars(plot)
    white = colors(plot)["Not recorded"]
    assert white.upper() == "#FFFFFF"


def test_the_legend_counts_the_subjects_of_what_occurs():
    many = STAGE3.dropna(subset="BESTCHG")["BOR"].value_counts()
    want = [f"{r} ({many[r]})" for r in RESPONSES if r in many]
    assert [t for t in legend(trial()) if "(" in t] == want
    every = legend(draw(color="resp", levels={"resp": [*RESPONSES]}))
    assert "NE (0)" in every
    lost = SIX.assign(change=[1.0, 2, 3, 4, 5, np.nan])
    assert not any(t.startswith("CR") for t in legend(draw(lost, color="resp")))


def test_not_evaluable_does_not_look_like_not_recorded():
    data = pd.DataFrame({"id": ["a", "b"], "change": [6.0, 2], "r": ["NE", None]})
    look = colors(draw(data, color="r"))
    unknown, known = (brightness(look[k]) for k in ("Not recorded", "NE"))
    assert (unknown + 0.05) / (known + 0.05) > 1.5


def test_the_note_counts_who_has_no_bar():
    subject_data = pd.DataFrame({"id": list("abcdefgh")})
    data = SIX.assign(change=[1.0, 2, 3, 4, 5, np.nan])
    assert ts.plot.waterfall(
        data, "change", id="id", subject_data=subject_data
    ).notes == (
        "3 of 8 subjects are not shown: 2 with no row in the data, 1 with no value.",
    )


def test_the_height_is_never_sorted_as_text_or_doubled():
    with pytest.raises(InputError, match="Subject b has more than one change"):
        draw(pd.concat([SIX, SIX.iloc[[1]]]))
    both = pd.DataFrame({"id": ["a", "a"], "r": ["PR", "NE"]})
    with pytest.raises(InputError, match="two values of r"):
        draw(color={"data": both, "value": "r"})


def test_a_line_at_0_and_no_other_until_it_is_added():
    def across(plot):
        return [s for s in plot._layout_of().strokes if s.part == "reflines"]

    plot = trial()
    assert len(across(plot)) == 1
    more = plot.add_refline(y=20, label="+20%").add_refline(y=-30, label="-30%")
    assert len(across(more)) == 3
    assert {"+20%", "\N{MINUS SIGN}30%"} <= {*printed(more)}
    assert not faults(more._layout_of())


def test_the_x_axis_counts_the_subjects():
    assert "Subjects (n = 6)" in printed(draw(), "axis_labels")
    label = printed(draw().x_axis(label="Patients"), "axis_labels")
    assert "Patients" in label and "Subjects (n = 6)" not in label
    two = draw(panels="arm")
    assert printed(two, "panel_labels") == ["x (n = 3)", "y (n = 3)"]
    assert printed(two, "axis_labels").count("Subjects") == 2


# ---- values at the bars


def test_a_cut_bar_prints_its_real_value():
    plot = draw().y_axis(limits=(-50, 100))
    assert [number(t) for t in printed(plot, "data_labels")] == [138, -100]
    assert plot.numbers["value"].tolist()[0] == 138.4
    page = plot._layout_of()
    p = page.plots[0]
    high, low = (t.corners for t in page.texts if t.part == "data_labels")
    assert high[:, 1].min() >= p.bottom + p.high
    assert low[:, 1].max() <= p.bottom
    assert not faults(page)
    hidden = plot.data_labels(visible=False)
    assert not printed(hidden, "data_labels")


def test_the_axis_that_cuts_says_so():
    assert not any("range of the axes" in n for n in draw().notes)
    notes = " ".join(draw().y_axis(limits=(None, 100)).notes)
    assert "Outside the range of the axes: a part of the bars." in notes


def test_all_values_can_be_printed_at_the_end_of_their_bars():
    plot = draw().data_labels()
    page = plot._layout_of()
    assert [number(t) for t in texts(page, "data_labels")] == [
        138, 25, 4, -12, -40, -100,
    ]  # fmt: skip
    zero = float(page.plots[0].at(0, 0)[1])
    for t in page.texts:
        if t.part == "data_labels":
            up = t.corners[:, 1].min() >= zero
            assert up == (number(ts.plot._measure.plain(t.line)) > 0)
    assert not faults(page)


def test_values_of_many_cut_bars_without_room_stand_in_the_note():
    data = pd.DataFrame({"id": range(200), "change": np.linspace(150, -90, 200)})
    plot = draw(data).y_axis(limits=(None, 145))
    many = data["change"][data["change"] > 145].round().astype(int)
    assert len(many) == 5
    note = "Values of the cut bars: " + "150, 149, 148, 146 and 145."
    assert note in plot.notes and not printed(plot, "data_labels")
    more = " ".join(draw(data).y_axis(limits=(None, 100)).notes)
    assert "Values of the 42 cut bars: 101 to 150." in more


def test_small_changes_keep_a_decimal():
    data = SIX.assign(change=[1.5, 0.4, 0.2, -0.3, -1.2, -2])
    want = ["1.5", "0.4", "0.2", "-0.3", "-1.2", "-2.0"]
    got = printed(draw(data).data_labels(), "data_labels")
    assert [t.replace("\N{MINUS SIGN}", "-") for t in got] == want


# ---- two bars of a subject


def test_a_pair_stands_side_by_side():
    two = pd.concat([SIX.assign(kind="First"), SIX.assign(kind="Second", change=-5.0)])
    two = two[~((two["id"] == "f") & (two["kind"] == "Second"))]
    plot = draw(two, pair="kind")
    assert len(plot.numbers) == 11
    places = plot.numbers.groupby("place")["subject"].unique()
    assert [*map(len, places)] == [1] * 6
    assert [p[0] for p in places] == list("abcdef")
    found = sorted(
        (float(a), float(b))
        for m in marks(plot)
        for a, b in zip(m.x, m.x2, strict=True)
    )
    assert all(b <= c + 1e-9 for (_, b), (c, _) in pairwise(found))
    assert {"First", "Second"} <= {*legend(plot)} and "Bars" not in legend(plot)
    hatches = {m.own.get("hatch", "") for m in marks(plot)}
    assert len(hatches) == 2


def test_the_higher_bar_of_a_pair_decides_the_place():
    two = pd.DataFrame(
        {"id": list("aabb"), "change": [-50, 10, 5, 6], "t": [1, 2, 1, 2]}
    )
    assert draw(two, pair="t").numbers["subject"].tolist() == list("aabb")


def test_a_pair_without_a_name_is_an_error():
    two = pd.concat([SIX.assign(kind="First"), SIX.assign(kind=None)])
    with pytest.raises(InputError, match="pair=: kind is empty in some rows"):
        draw(two, pair="kind")


def test_samples_of_a_pair_have_the_color_of_the_bars():
    two = pd.concat([SIX.assign(kind="First"), SIX.assign(kind="Second")])
    plot = draw(two, pair="kind")
    looks = plot._looks()
    keys = {
        looks.look(e.entry.part, e.entry.group, own=e.entry.own)["color"]
        for e in plot._layout_of().keys
    }
    assert keys == {*colors(plot).values()}


# ---- symbols at the bars


def test_symbols_stand_beyond_their_bar():
    plot = trial(marks={"Ongoing": {"where": {"EOTSTT": "ONGOING"}}})
    here = STAGE3.dropna(subset="BESTCHG")
    want = here[here["EOTSTT"] == "ONGOING"]
    rows = plot.numbers.query("mark == 'Ongoing'")
    assert {*rows["subject"]} == {*want["USUBJID"]} and len(want) > 2
    assert f"Ongoing ({len(want)})" in legend(plot)
    p = plot._layout_of().plots[0]
    ends = {float(x): float(y) for m in p.marks if m.part == "bars"
            for x, y in zip(*p.at((m.x + m.x2) / 2, m.y2), strict=True)}  # fmt: skip
    zero = float(p.at(0, 0)[1])
    found = signs(plot, "Ongoing")
    assert len(found) == len(want)
    for x, y in found:
        end = ends[min(ends, key=lambda k: abs(k - x))]
        assert 3 < (y - end if end >= zero else end - y) < 9


def test_two_symbols_of_a_bar_stand_one_beyond_the_other_and_close_the_gap():
    plot = draw(marks={"One": {}, "Two": {}})
    one, two = signs(plot, "One"), signs(plot, "Two")
    assert len(one) == 6
    for (x, y), (x2, y2) in zip(one, two, strict=True):
        assert x == x2 and abs(y - y2) > 6
    alone = plot.marks(group="One", visible=False)
    for (_, y), (_, y2) in zip(beyond(alone, "Two"), beyond(plot, "One"), strict=True):
        assert y == pytest.approx(y2)


def test_symbols_stand_beyond_the_printed_value():
    plot = draw(marks={"One": {}}).data_labels()
    page = plot._layout_of()
    labels = [t.corners for t in page.texts if t.part == "data_labels"]
    for x, y in signs(plot, "One"):
        for box in labels:
            (a, b), (c, d) = box.min(axis=0), box.max(axis=0)
            assert not (a - 2 < x < c + 2 and b - 2 < y < d + 2)
    cut = draw(marks={"One": {}}).y_axis(limits=(-50, 100))
    p = cut._layout_of().plots[0]
    ys = [y for _, y in signs(cut, "One")]
    assert max(ys) > p.bottom + p.high and min(ys) < p.bottom
    assert not faults(cut._layout_of())


def test_marks_have_different_looks_until_the_user_says_one():
    plot = draw(marks={"One": {}, "Two": {}, "Three": {}})
    looks = plot._looks()
    seen = [looks.look("marks", m.group, own=m.own) for m in marks(plot, "marks")]
    assert len({(v["marker"], v["color"]) for v in seen}) == 3
    said = plot.marks(group="Two", marker="star", color="black")._looks()
    (two,) = [m for m in marks(plot, "marks") if m.group == "Two"]
    look = said.look("marks", "Two", own=two.own)
    assert (look["marker"], look["color"]) == ("*", "black")


def test_a_mark_can_split_by_the_values_of_another_table():
    plot = trial(color=None, marks={"Confirmed": {"data": ADRS, "split": "AVALC"}})
    names = [t for t in legend(plot) if t.startswith("Confirmed")]
    here = {*STAGE3.dropna(subset="BESTCHG")["USUBJID"]}
    own = ADRS[ADRS["USUBJID"].isin(here)].groupby("AVALC")["USUBJID"].nunique()
    assert names == [f"Confirmed: {r} ({own[r]})" for r in RESPONSES if r in own]


@pytest.mark.parametrize(
    ("said", "text"),
    [
        ({"M": {"day": "d"}}, "no axis of time"),
        ({"M": {"text": "id"}}, "no room between the bars"),
        ({"M": {"symbol": "star"}}, r"'symbol' is a method: \.marks"),
        ({"M": {"color": "red"}}, r"'color' is a method: \.marks"),
        ({"M": {"wher": {}}}, "'where'"),
        (["M"], "marks="),
        ({"PR": {}}, "'PR' is also a value of resp"),
    ],
)
def test_words_of_marks_that_do_not_fit(said, text):
    with pytest.raises(InputError, match=text):
        draw(color="resp", marks=said)


# ---- few, many, odd


@pytest.mark.parametrize("n", [0, 1, 2])
def test_a_few_subjects_are_no_blocks(n):
    plot = draw(SIX.head(n)).add_refline(y=20)
    page = plot._layout_of()
    assert not faults(page) and len(plot.numbers) == n
    p = page.plots[0]
    for m in marks(plot):
        wide = (p.x.scale(m.x2) - p.x.scale(m.x)) * p.wide
        assert (wide < p.wide / 12).all()
    if not n:
        assert "No values" in printed(plot)


def test_only_missing_values():
    plot = draw(SIX.assign(change=np.nan))
    assert plot.notes == ("6 of 6 subjects are not shown: 6 with no value.",)
    assert "No values" in printed(plot)


def test_an_empty_choice_is_an_error():
    with pytest.raises(InputError, match="where=: no rows are left"):
        draw(where={"change": ">1000"})


@pytest.mark.parametrize(
    "data",
    [
        SIX.assign(change=0.0), SIX.assign(change=7.0),
        SIX.assign(change=-7.0),
        SIX.assign(arm=[f"{'Long ' * 9}{i}" for i in "abcdef"]),
    ],
)  # fmt: skip
def test_odd_data_stay_readable(data):
    plot = draw(data, by="arm", marks={"Event": {}}).data_labels()
    for one in (plot, plot.layout(width=3.5), plot.font(fontsize=12)):
        assert not faults(one._layout_of())


def test_a_missing_panel_is_counted():
    data = SIX.assign(half=["1", "1", "2", "2", None, "2"])
    plot = draw(data, panels="half")
    assert "Not shown: 1 subject with missing half." in plot.notes
    assert [len(bars(plot, i)) for i in (0, 1)] == [2, 3]


def test_help_and_errors_name_no_trial_column():
    with pytest.raises(InputError, match="give your data first"):
        ts.plot.waterfall()
    with pytest.raises(
        InputError, match=r'waterfall\(\): name the variable .* y="change"'
    ):
        ts.plot.waterfall(SIX, id="id")
    with pytest.raises(InputError, match="table first, then the variable 'change'"):
        ts.plot.waterfall("change", SIX, id="id")
    with pytest.raises(InputError, match="it holds dates"):
        draw(SIX.assign(change=pd.Timestamp("2024-01-31")))


def test_the_text_for_a_screen_reader():
    assert draw(color="resp").alt.startswith("Waterfall plot of change, 6 subjects")


def test_the_title_of_the_colors_stands_beside_that_of_the_symbols():
    plot = draw(color="resp", labels={"resp": "Response"}, marks={"Died": {}})
    page = plot._layout_of()
    bold = {ts.plot._measure.plain(t.line): t for t in page.texts
            if t.part == "legend" and t.font.bold}  # fmt: skip
    assert [*bold] == ["Response", "Symbols"]
    first = next(t for t in page.texts if ts.plot._measure.plain(t.line)[:2] == "CR")
    assert first.y == pytest.approx(bold["Response"].y)
    assert "Best" in legend(plot.legend(title="Best"))
    assert "Response" not in legend(plot.legend(title="Best"))


def test_the_numbers_have_nothing_where_there_is_nothing():
    """A bar has no mark. The word "None" would be a value."""
    marks_of = draw(marks={"Died": {"where": {"resp": "PD"}}}).numbers["mark"]
    assert marks_of.isna().sum() == 6 and "None" not in {*marks_of}


def test_no_line_crosses_the_words_no_values():
    plot = draw(SIX.assign(change=np.nan))
    assert "No values" in texts(plot._layout_of())
    assert not plot._spec.refs


@pytest.mark.parametrize("marker", ["x", "plus", "cross", "circle", "arrow"])
def test_a_symbol_has_the_color_that_the_user_says(marker):
    """An x is only its edge. The white edge around a full symbol hid it."""
    plot = draw(marks={"Died": {"where": {"resp": "PD"}}})
    plot = plot.marks(group="Died", marker=marker, color="green")
    m = next(m for m in marks(plot, "marks"))
    look = marker_look(plot._looks().look("marks", "Died", "", own=m.own))
    filled = marker != "x"
    assert look["markerfacecolor" if filled else "markeredgecolor"] == "green"


def test_levels_name_the_columns_of_another_table():
    """Of the symbols and of the colors. ``levels`` is written once."""
    said = {"levels": {"resp": {"Response": ["CR", "PR"], "No response": ["SD", "PD"]}}}
    other = SIX[["id", "resp"]]
    plot = draw(SIX.drop(columns="resp"), marks={"Seen": {"data": other,
                "split": "resp"}}, **said)  # fmt: skip
    assert {"Seen: Response (2)", "Seen: No response (4)"} <= {*legend(plot)}
    plot = draw(
        SIX.drop(columns="resp"), color={"data": other, "value": "resp"}, **said
    )
    assert not {"CR", "PR"} & {t.split(" (")[0] for t in legend(plot)}
    assert any(t.startswith("Response (") for t in legend(plot))


def test_an_empty_label_leaves_the_name_out():
    assert "change" in printed(draw(), "axis_labels")
    assert "change" not in printed(draw().y_axis(label=""), "axis_labels")


def test_a_symbol_alone_is_explained_too():
    assert "Died (2)" in legend(draw(marks={"Died": {"where": {"resp": "PD"}}}))


@pytest.mark.parametrize(("n", "apart"), [(20, True), (147, True), (400, False)])
def test_each_subject_can_be_seen_as_long_as_a_gap_can(n, apart):
    """147 bars without a gap were one block of color. At 400, gaps are stripes."""
    data = pd.DataFrame({"id": range(n), "change": np.linspace(60, -100, n)})
    (bars,) = marks(draw(data))
    gaps = np.sort(bars.x)[1:] - np.sort(bars.x2)[:-1]
    assert np.allclose(gaps, 0.16 if apart else 0, atol=1e-9)
