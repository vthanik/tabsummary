"""Rings of categories: every piece against a count of the rows."""

from __future__ import annotations

from collections import Counter
from itertools import pairwise
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from matplotlib.colors import to_hex
from matplotlib.patches import Wedge
from reading import check_readable, drawn, texts, words

import tabsummary as ts
from tabsummary import InputError
from tabsummary._old_plot.sunburst import sunburst

RNG = np.random.default_rng(5)
ROWS = pd.DataFrame(
    {
        "id": RNG.integers(0, 80, 300),
        "system": RNG.choice(["Skin", "Heart", "Eye"], 300, p=[0.5, 0.3, 0.2]),
        "term": RNG.choice(["Red", "Pain", "Other sign"], 300, p=[0.6, 0.3, 0.1]),
        "grade": RNG.choice(["Mild", "Moderate", "Severe"], 300, p=[0.6, 0.3, 0.1]),
    }
)
PEOPLE = pd.DataFrame({"id": range(80), "arm": ["Drug", "Placebo"] * 40})


def wedges(page: Any) -> list[list[tuple[float, float]]]:
    """Start and end of each piece, as shares of the circle clockwise from the top."""
    rings: dict[float, list[tuple[float, float]]] = {}
    for p in page.findobj(Wedge):
        start, end = (90 - p.theta2) / 360, (90 - p.theta1) / 360
        rings.setdefault(p.r, []).append((start, end))
    # A ring begins where the one inside of it ends.
    ends = sorted({(round(p.r - p.width, 6), p.r) for p in page.findobj(Wedge)})
    for (_, outer), (inner, _) in pairwise(ends):
        assert inner == pytest.approx(outer)
    return [rings[r] for r in sorted(rings)]


def by_hand(data: pd.DataFrame, *columns: str) -> dict[tuple[str, ...], int]:
    rows = data[list(columns)].itertuples(index=False, name=None)
    return dict(Counter(rows))


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_each_piece_is_as_wide_as_its_count_and_stands_outside_its_part(
    engine: str,
) -> None:
    data = pl.from_pandas(ROWS) if engine == "polars" else ROWS
    got = sunburst(data, ["system", "term", "grade"], smallest=0)
    rings = wedges(got.figure)
    assert len(rings) == 3
    start = dict.fromkeys(((),), 0.0)
    for ring, columns in enumerate(
        (["system"], ["system", "term"], ["system", "term", "grade"])
    ):
        counts = by_hand(ROWS, *columns)
        path = sorted(
            counts,
            key=lambda k: [
                -by_hand(ROWS, *columns[: i + 1])[k[: i + 1]] for i in range(len(k))
            ],
        )
        drawn_ = sorted(rings[ring])
        assert len(drawn_) == len(path)
        next_start: dict[tuple[str, ...], float] = {}
        for (a, b), key in zip(drawn_, path, strict=True):
            assert b - a == pytest.approx(counts[key] / 300)
            assert a == pytest.approx(start[key[:-1]], abs=1e-9)
            next_start[key] = a
            start[key[:-1]] = b
        start = next_start
    assert start


def test_the_names_and_numbers_are_printed() -> None:
    got = sunburst(ROWS, ["system", "term"], unit="events")
    seen = words(got.figure)
    want = Counter(
        f"{t} ({n})" for (_, t), n in by_hand(ROWS, "system", "term").items()
    )
    for text, times in want.items():
        assert seen.count(text) == times
    for n in by_hand(ROWS, "system").values():
        assert str(n) in seen
    assert "300" in seen and "events" in seen
    assert got.notes == ()
    # A name stands on the side of its piece.
    renderer = drawn(got.figure)
    middle = got.figure.get_window_extent(renderer).width / 2
    rows = got.frame[got.frame["ring"] == 2]
    at = [(a + b) / 2 for a, b in sorted(wedges(got.figure)[1])]
    for text, share in zip(
        [f"{n} ({c})" for n, c in zip(rows["name"], rows["count"], strict=True)],
        at,
        strict=True,
    ):
        sides = {
            t.get_window_extent(renderer).x0 > middle
            for t in texts(got.figure)
            if t.get_text() == text
        }
        assert (share < 0.5) in sides


def test_the_frame_holds_what_is_drawn() -> None:
    frame = sunburst(ROWS, ["system", "term"]).frame
    second = frame[frame["ring"] == 2]
    got = {(r.inside, r.name_): r.count_ for r in second.rename(
        columns={"name": "name_", "count": "count_"}).itertuples()}  # fmt: skip
    assert got == by_hand(ROWS, "system", "term")
    assert second["percent"].tolist() == pytest.approx(
        [100 * n / 300 for n in second["count"]]
    )


SMALL = pd.DataFrame(
    {
        "a": ["Big"] * 96 + ["Tiny"] * 4,
        "b": ["x"] * 90 + ["p"] * 3 + ["q"] * 2 + ["r"] + ["u", "u", "v", "w"],
    }
)


def test_small_pieces_are_joined_within_their_part_and_the_note_counts_them() -> None:
    got = sunburst(SMALL, ["a", "b"], smallest=0.035, unit="events")
    second = got.frame[got.frame["ring"] == 2]
    # p, q and r are joined. All pieces of Tiny are small, so it stays whole.
    pieces = list(zip(second["inside"], second["name"], second["count"], strict=True))
    assert pieces == [("Big", "x", 90), ("Big", "Other", 6)]
    assert got.notes == (
        "Other = 3 small segments with 6 events.",
        "1 segment is not subdivided because all parts are below 3.5% of the "
        "total.",
    )
    whole = sunburst(SMALL, ["a", "b"], smallest=0)
    assert (whole.frame["ring"] == 2).sum() == 7
    # The limit itself is not below the limit, and one small piece keeps its name.
    edge = sunburst(SMALL, ["a", "b"], smallest=0.02)
    assert [n for n in edge.frame["name"]] == ["Big", "Tiny", "x", "p", "q", "r", "u",
        "Other"]  # fmt: skip


def test_three_rings_join_more_than_two() -> None:
    data = pd.DataFrame({"a": ["A"] * 200, "b": ["x"] * 194 + ["y"] * 3 + ["z"] * 3})
    assert "Other" not in sunburst(data, ["a", "b"]).frame["name"].tolist()
    data["c"] = data["b"]
    assert "Other" in sunburst(data, ["a", "b", "c"]).frame["name"].tolist()


def test_the_first_ring_has_at_most_eight_names() -> None:
    names = [f"S{i}" for i in range(12)]
    data = pd.DataFrame({"a": np.repeat(names, range(10, 22)), "b": "x"})
    got = sunburst(data, ["a", "b"], unit="events")
    first = got.frame[got.frame["ring"] == 1]
    assert first["name"].tolist() == [*(f"S{i}" for i in range(11, 3, -1)), "Other"]
    assert first["count"].tolist()[-1] == 10 + 11 + 12 + 13
    assert got.notes == ("Other = 4 small segments with 46 events.",)
    fills = {(to_hex(p.get_facecolor()), p.get_hatch())
             for p in got.figure.findobj(Wedge) if p.r < 63}  # fmt: skip
    assert len(fills) == 9


def test_each_group_has_a_page_with_its_own_rows() -> None:
    got = sunburst(ROWS, ["system", "term"], id="id", out_of=PEOPLE, by="arm")
    assert len(got.pages) == 2
    both = ROWS.merge(PEOPLE, on="id")
    colors = []
    for page, arm in zip(got.pages, ["Drug", "Placebo"], strict=True):
        own = both[both["arm"] == arm]
        want = sorted(by_hand(own, "system").values(), reverse=True)
        shares = [b - a for a, b in sorted(wedges(page)[0])]
        assert shares == pytest.approx([n / len(own) for n in want])
        assert arm in words(page) and str(len(own)) in words(page)
        names = sorted(by_hand(own, "system"), key=lambda k: -by_hand(own, "system")[k])
        inner = [p for p in page.findobj(Wedge) if p.r < 63]
        colors.append({n: p.get_facecolor() for n, p in zip(names, inner, strict=True)})
    assert colors[0] == colors[1]
    trial = ts.subject_data(PEOPLE, id="id", by="arm")
    same = trial.plot.sunburst(ROWS, ["system", "term"])
    pd.testing.assert_frame_equal(same.frame, got.frame)


def test_a_missing_value_is_a_piece_of_its_own_and_stands_last() -> None:
    data = ROWS.assign(system=ROWS["system"].where(ROWS["system"] != "Skin"))
    first = sunburst(data, ["system", "term"]).frame.query("ring == 1")
    assert first["name"].tolist() == ["Heart", "Eye", "Not recorded"]
    assert first["count"].tolist()[-1] == (ROWS["system"] == "Skin").sum()


def test_levels_give_the_order_and_other_values_are_counted_in_a_note() -> None:
    asked = {"system": ["Eye", "Skin"]}
    got = sunburst(ROWS, ["system", "term"], levels=asked)
    assert got.frame.query("ring == 1")["name"].tolist() == ["Eye", "Skin"]
    left = (ROWS["system"] == "Heart").sum()
    assert got.notes == (f"Excluded: {left} records with another value of system.",)
    got = sunburst(ROWS, ["system", "term"], levels=asked, id="id")
    who = ROWS[ROWS["system"] == "Heart"]["id"].nunique()
    said = f"Excluded: {left} records of {who} subjects with another value of system."
    assert got.notes[0] == said

    # A row that is left out of the second ring is not in the first ring either.
    got = sunburst(ROWS, ["system", "term"], levels={"term": ["Red", "Pain"]})
    own = ROWS[ROWS["term"] != "Other sign"]
    first = got.frame.query("ring == 1")
    counts = dict(zip(first["name"], first["count"], strict=True))
    assert counts == own["system"].value_counts().to_dict()
    assert str(len(own)) in words(got.figure)


def test_an_outer_piece_has_a_lighter_color_and_the_legend_goes_by_size() -> None:
    got = sunburst(ROWS, ["system", "term", "grade"], smallest=0)
    light: dict[float, list[float]] = {}
    for p in got.figure.findobj(Wedge):
        if p.theta2 > 80 and p.theta1 < 90:  # the first piece of each ring
            light.setdefault(p.r, []).append(sum(p.get_facecolor()[:3]))
    first = [light[r][0] for r in sorted(light)]
    assert first[0] < first[1] < first[2]
    order = got.frame.query("ring == 1")["name"].tolist()
    assert order == ["Skin", "Heart", "Eye"]
    assert [w for w in words(got.figure) if w in order] == order


def test_many_names_stand_one_below_the_other_beside_the_circle() -> None:
    names = [f"Number {i} {LONG}" for i in range(60)]
    data = pd.DataFrame(
        {"a": ["Big"] * 2000 + ["Small"] * 60, "b": ["x"] * 2000 + names}
    )
    got = sunburst(data, ["a", "b"], smallest=0)
    check_readable(got)
    beside = [t for t in texts(got.figure) if t.get_text().startswith("Number")]
    assert len(beside) == 60
    box = max(got.figure.findobj(Wedge), key=lambda p: p.r).get_window_extent()
    assert box.height == pytest.approx(box.width, rel=0.01)  # a circle, no egg
    # So many names have one line each, and few have two.
    assert not any("\n" in t.get_text() for t in beside)
    few = sunburst(data.iloc[1500:2004], ["a", "b"], smallest=0)
    assert sum("\n" in t for t in words(few.figure)) == 4


def test_severity_goes_from_light_to_dark() -> None:
    got = sunburst(ROWS, ["grade", "system"])
    inner = [p for p in got.figure.findobj(Wedge) if p.r < 63]
    light = [sum(p.get_facecolor()[:3]) for p in inner]
    assert got.frame.query("ring == 1")["name"].tolist() == [
        "Mild", "Moderate", "Severe"]  # fmt: skip
    assert light == sorted(light, reverse=True) and len(set(light)) == 3


LONG = "A very long name of a category with many words that go on and on and on"


@pytest.mark.parametrize("groups", [1, 3, 8])
@pytest.mark.parametrize("rings", [2, 3])
def test_nothing_is_cut_off_or_lies_over_another_text(groups: int, rings: int) -> None:
    rng = np.random.default_rng(groups)
    first = [f"Group {i} {LONG if i == 2 else ''}" for i in range(groups)]
    data = pd.DataFrame(
        {
            "a": rng.choice(first, 500),
            "b": rng.choice(
                [LONG, "Pneumonoultramicroscopicsilicosis", "x", None], 500
            ),
            "c": rng.choice(["p", "q", LONG], 500),
        }
    )
    got = sunburst(data, ["a", "b", "c"][:rings], smallest=0)
    for t in texts(got.figure):
        if t.get_rotation() % 90:
            t.set_visible(False)  # its box is wider than the text
    check_readable(got)
    # The full name is in the table even when the picture shortens it.
    assert LONG in got.frame["name"].tolist()


def test_a_name_along_the_radius_stays_in_its_piece() -> None:
    data = ROWS.assign(term=ROWS["term"] + " and a longer name of this term")
    got = sunburst(data, ["system", "term", "grade"], smallest=0)
    page = got.figure
    drawn(page)
    turned = [t for t in texts(page) if t.get_rotation() % 360]
    assert len(turned) > 4
    width = min(p.width for p in page.findobj(Wedge) if 100 < p.r < 140)
    for t in turned:
        assert -90 <= (t.get_rotation() + 180) % 360 - 180 <= 90
        turn = t.get_rotation()
        t.set_rotation(0)
        assert t.get_window_extent().width * 72 / page.dpi < width
        t.set_rotation(turn)


def test_one_row_and_no_rows() -> None:
    one = sunburst(ROWS.iloc[:1], ["system", "term"], unit="events")
    assert one.frame["percent"].tolist() == [100, 100]
    assert "event" in words(one.figure)
    none = sunburst(ROWS.iloc[:0], ["system", "term"], unit="events")
    assert words(none.figure) == ["0", "events"]
    check_readable(none)


def test_colors_and_alt_text() -> None:
    got = sunburst(ROWS, ["system", "term"], unit="events", colors={"Eye": "#123456"})
    inner = [p for p in got.figure.findobj(Wedge) if p.r < 63]
    names = got.frame.query("ring == 1")["name"].tolist()
    assert to_hex(inner[names.index("Eye")].get_facecolor()) == "#123456"
    share = 100 * (ROWS["system"] == "Skin").mean()
    assert got.alt.startswith("Rings of parts. 300 events. First ring: ")
    assert f"Skin {share:.0f}%" in got.alt


@pytest.mark.parametrize(
    ("rings", "more", "say"),
    [
        ("system", {}, "write two or three columns"),
        (["system"], {}, "write two or three columns"),
        (["system", "term", "grade", "id"], {}, "write two or three columns"),
        (["system", "system"], {}, "a column is listed twice"),
        (["system", "trem"], {}, "Did you mean 'term'"),
        (["system", "term"], {"smallest": 2}, "proportion from 0 to 0.5, not 2"),
        (["system", "term"], {"smallest": True}, "write a proportion from 0 to 0.5"),
        (["system", "term"], {"colors": {"Eya": "red"}}, "Did you mean 'Eye'"),
        (["system", "term"], {"size": (3, 2)}, "needs a height of"),
    ],
)
def test_a_wrong_question_says_what_to_write(rings: Any, more: Any, say: str) -> None:
    with pytest.raises(InputError, match=say):
        sunburst(ROWS, rings, **more)


def test_the_legend_has_a_title_if_the_column_has_a_label() -> None:
    assert "system" not in words(sunburst(ROWS, ["system", "term"]).figure)
    for place in ("top", "right"):
        got = sunburst(
            ROWS, ["system", "term"], labels={"system": "Organ"}, legend=place
        )
        assert "Organ" in words(got.figure)
        check_readable(got)


@pytest.mark.parametrize("small", [5, 22, 60])
def test_no_line_to_a_name_runs_over_the_rings(small: int) -> None:
    names = ["x"] * 80 + ["y"] * 56 + ["z"] * 40 + [f"Sign {i}" for i in range(small)]
    data = pd.DataFrame({"a": ["Skin"] * len(names), "b": names})
    page = sunburst(data, ["a", "b"], smallest=0).figure
    ring = max(page.findobj(Wedge), key=lambda p: p.r)
    lines = [np.array(line.get_xydata()) - ring.center for line in page.axes[0].lines]
    assert len(lines) == small + 3
    share = np.linspace(0, 1, 50)[:, None]
    for places in lines:
        for one, other in pairwise(places):
            way = one * (1 - share) + other * share
            assert np.hypot(*way.T).min() > ring.r - 0.01


def test_the_largest_part_begins_at_the_top_if_the_names_have_room() -> None:
    got = sunburst(ROWS, ["system", "term"])
    assert min(wedges(got.figure)[0])[0] == pytest.approx(0)


def test_the_note_counts_the_small_parts_of_each_page() -> None:
    data = pd.DataFrame({"id": range(230), "a": "Skin", "b": "Red"})
    data["arm"] = ["Drug"] * 100 + ["Placebo"] * 130
    data.loc[[0, 1, 2, 100, 101], "b"] = ["p", "q", "r", "p", "q"]
    got = sunburst(data, ["a", "b"], id="id", by="arm", smallest=0.02)
    assert got.notes[0] == (
        "Other = 3 small segments with 3 subjects (Drug), 2 small segments with 2 "
        "subjects (Placebo)."
    )
