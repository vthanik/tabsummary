"""Rings of categories: every segment against a count of the rows."""

from __future__ import annotations

from collections import Counter
from itertools import pairwise
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts
from matplotlib.colors import to_hex
from matplotlib.path import Path as MplPath

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot import sunburst
from tabsummary.plot._colors import brightness
from tabsummary.plot._measure import plain
from tabsummary.plot._paint import drawn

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
LONG = "A very long name of a category with many words that go on and on and on"


def segments(page: Any) -> list[Any]:
    return [m for m in page.marks if m.part == "areas"]


def center(page: Any) -> Any:
    """Of the circle through the outer edges of the first ring."""
    first = [m for m in segments(page) if not m.own["tint"]]
    x, y = (np.concatenate([getattr(m, k)[: len(m.x) // 2] for m in first])
            for k in "xy")  # fmt: skip
    a = np.column_stack([2 * x, 2 * y, np.ones(len(x))])
    return np.linalg.lstsq(a, x**2 + y**2)[0][:2]


def rings(page: Any) -> list[list[tuple[float, float]]]:
    """Start and end of each segment, as parts of the circle clockwise from the top."""
    middle, out = center(page), {}
    for m in segments(page):
        x, y = m.x - middle[0], m.y - middle[1]
        half = len(x) // 2  # the outer edge, then the inner one back
        assert np.ptp(np.hypot(x, y)[:half]) == pytest.approx(0, abs=1e-6)
        turn = np.unwrap(np.arctan2(x[:half], y[:half])) / (2 * np.pi)
        start = turn[0] % 1 if turn[0] % 1 < 1 - 1e-9 else 0.0
        edges = (round(np.hypot(x, y).min(), 6), round(np.hypot(x, y).max(), 6))
        out.setdefault(edges, []).append((start, start + turn[-1] - turn[0]))
    for (_, outer), (inner, _) in pairwise(sorted(out)):
        assert inner == pytest.approx(outer)  # no gap between the rings
    return [out[r] for r in sorted(out)]


def by_hand(data: pd.DataFrame, *columns: str) -> dict[tuple[str, ...], int]:
    return dict(Counter(data[list(columns)].itertuples(index=False, name=None)))


@pytest.mark.parametrize("engine", ["pandas", "polars"])
def test_each_segment_is_as_wide_as_its_count_and_lies_outside_its_part(
    engine: str,
) -> None:
    data = pl.from_pandas(ROWS) if engine == "polars" else ROWS
    columns = ["system", "term", "grade"]
    found = rings(sunburst(data, columns, combine_below=0)._layout_of())
    assert len(found) == 3
    start = {(): 0.0}
    for ring in range(3):
        counts = by_hand(ROWS, *columns[: ring + 1])
        path = sorted(
            counts,
            key=lambda k: [
                -by_hand(ROWS, *columns[: i + 1])[k[: i + 1]] for i in range(len(k))
            ],
        )
        assert len(found[ring]) == len(path)
        following: dict[tuple[str, ...], float] = {}
        for (a, b), key in zip(found[ring], path, strict=True):
            assert b - a == pytest.approx(counts[key] / 300)
            assert a == pytest.approx(start[key[:-1]], abs=1e-9)
            following[key] = a
            start[key[:-1]] = b
        start = following


def test_the_names_and_numbers_are_printed() -> None:
    plot = sunburst(ROWS, ["system", "term"], unit="events")
    page = plot._layout_of()
    seen, middle = texts(page), center(page)
    want = Counter(
        f"{t} ({n})" for (_, t), n in by_hand(ROWS, "system", "term").items()
    )
    for text, times in want.items():
        assert seen.count(text) == times
    for n in by_hand(ROWS, "system").values():
        assert str(n) in seen
    assert "300" in seen and "events" in seen and plot.notes == ()
    # A name is on the side of its segment.
    rows = plot.numbers.query("ring == 2")
    for name, n, (a, b) in zip(
        rows["name"], rows["count"], rings(page)[1], strict=True
    ):
        own = [t for t in page.texts if plain(t.line) == f"{name} ({n})"]
        assert ((a + b) / 2 < 0.5) in {t.x > middle[0] for t in own}


def test_the_numbers_hold_what_is_drawn() -> None:
    plot = sunburst(ROWS, ["system", "term"])
    second = plot.numbers.query("ring == 2")
    got = dict(
        zip(zip(second["inside"], second["name"], strict=True), second["count"],
            strict=True)
    )  # fmt: skip
    assert got == by_hand(ROWS, "system", "term")
    assert second["percent"].tolist() == pytest.approx(
        [100 * n / 300 for n in second["count"]]
    )
    percent = plot.results.query("statistic == 'percent' and ring == 1")["value"]
    assert percent.sum() == pytest.approx(100)


SMALL = pd.DataFrame(
    {
        "a": ["Big"] * 96 + ["Tiny"] * 4,
        "b": ["x"] * 90 + ["p"] * 3 + ["q"] * 2 + ["r"] + ["u", "u", "v", "w"],
    }
)


def test_small_segments_are_combined_within_their_part_and_a_note_counts_them() -> None:
    plot = sunburst(SMALL, ["a", "b"], combine_below=0.035, unit="events")
    second = plot.numbers.query("ring == 2")
    # p, q and r are combined. All segments of Tiny are small, so it stays whole.
    pieces = [*zip(second["inside"], second["name"], second["count"], strict=True)]
    assert pieces == [("Big", "x", 90), ("Big", "Other", 6)]
    assert plot.notes[:2] == (
        "Other = 3 small segments with 6 events.",
        "1 segment is not subdivided because all parts are below 3.5% of the total.",
    )
    whole = sunburst(SMALL, ["a", "b"], combine_below=0)
    assert (whole.numbers["ring"] == 2).sum() == 7
    # The limit itself is not below the limit, and one small segment keeps its name.
    edge = sunburst(SMALL, ["a", "b"], combine_below=0.02).numbers["name"].tolist()
    assert edge == ["Big", "Tiny", "x", "p", "q", "r", "u", "Other"]


def test_other_can_be_a_category_of_the_data() -> None:
    """What is combined had the same name, so two segments could not be told apart."""
    data = SMALL.replace({"x": "Other"})
    names = sunburst(data, ["a", "b"], combine_below=0.035).numbers["name"].tolist()
    assert names == ["Big", "Tiny", "Other", "All others"]


def test_three_rings_combine_more_than_two() -> None:
    data = pd.DataFrame({"a": ["A"] * 200, "b": ["x"] * 194 + ["y"] * 3 + ["z"] * 3})
    assert "Other" not in sunburst(data, ["a", "b"]).numbers["name"].tolist()
    data["c"] = data["b"]
    assert "Other" in sunburst(data, ["a", "b", "c"]).numbers["name"].tolist()


def test_the_first_ring_has_at_most_eight_names() -> None:
    names = [f"S{i}" for i in range(12)]
    data = pd.DataFrame({"a": np.repeat(names, range(10, 22)), "b": "x"})
    plot = sunburst(data, ["a", "b"], unit="events")
    first = plot.numbers.query("ring == 1")
    assert first["name"].tolist() == [*(f"S{i}" for i in range(11, 3, -1)), "Other"]
    assert first["count"].tolist()[-1] == 10 + 11 + 12 + 13
    assert plot.notes[0] == "Other = 4 small segments with 46 events."
    inner = [m for m in segments(plot._layout_of()) if not m.own["tint"]]
    assert len({(m.own["color"], m.own["hatch"]) for m in inner}) == 9


def test_each_group_has_a_picture_with_its_own_rows(tmp_path: Any) -> None:
    plot = sunburst(ROWS, ["system", "term"], id="id", subject_data=PEOPLE, by="arm")
    both = ROWS.merge(PEOPLE, on="id")
    colors = []
    for one, arm in zip(plot._pages(), ["Drug", "Placebo"], strict=True):
        page, own = one._layout_of(), both[both["arm"] == arm]
        counts = own["system"].value_counts()
        assert [b - a for a, b in rings(page)[0]] == pytest.approx([*counts / len(own)])
        assert arm in texts(page, "panel_labels") and str(len(own)) in texts(page)
        colors.append({m.group: m.own["color"] for m in segments(page)})
    assert len(plot._pages()) == 2 and colors[0] == colors[1]
    trial = ts.subject_data(PEOPLE, id="id", by="arm")
    same = trial.plot.sunburst(ROWS, ["system", "term"])
    pd.testing.assert_frame_equal(same.numbers, plot.numbers)
    plot.save(tmp_path / "rings-{arm}.png", dpi=40)
    assert {f.name for f in tmp_path.iterdir()} == {
        "rings-Drug.png", "rings-Placebo.png",
    }  # fmt: skip


def test_a_missing_value_is_a_segment_of_its_own_and_is_last() -> None:
    data = ROWS.assign(system=ROWS["system"].where(ROWS["system"] != "Skin"))
    first = sunburst(data, ["system", "term"]).numbers.query("ring == 1")
    assert first["name"].tolist() == ["Heart", "Eye", "Not recorded"]
    assert first["count"].tolist()[-1] == (ROWS["system"] == "Skin").sum()


def test_levels_give_the_order_and_other_values_are_counted_in_a_note() -> None:
    asked = {"system": ["Eye", "Skin"]}
    plot = sunburst(ROWS, ["system", "term"], levels=asked)
    assert plot.numbers.query("ring == 1")["name"].tolist() == ["Eye", "Skin"]
    lost = ROWS[ROWS["system"] == "Heart"]
    said = f"Excluded: {len(lost)} records with another value of system."
    assert plot.notes == (said,)
    plot = sunburst(ROWS, ["system", "term"], levels=asked, id="id")
    who = lost["id"].nunique()
    assert plot.notes[0] == (
        f"Excluded: {len(lost)} records of {who} subjects with another value of system."
    )
    # A row that is excluded in the second ring is not in the first ring either.
    plot = sunburst(ROWS, ["system", "term"], levels={"term": ["Red", "Pain"]})
    own = ROWS[ROWS["term"] != "Other sign"]
    first = plot.numbers.query("ring == 1").set_index("name")["count"]
    assert first.to_dict() == own["system"].value_counts().to_dict()
    assert str(len(own)) in texts(plot._layout_of())


def test_an_outer_segment_is_lighter_and_the_legend_goes_by_size() -> None:
    plot = sunburst(ROWS, ["system", "term", "grade"], combine_below=0)
    page, looks = plot._layout_of(), plot._looks()
    light = {
        m.own["tint"]: sum(int(c[i : i + 2], 16) for i in (1, 3, 5))
        for m in segments(page)
        if m.group == "Skin"
        for c in [looks.look("areas", m.group, own=m.own)["color"]]
    }
    assert light == dict(sorted(light.items(), key=lambda v: v[1])) and len(light) == 3
    assert texts(page, "legend") == ["Skin", "Heart", "Eye"]


def test_severity_goes_from_light_to_dark() -> None:
    plot = sunburst(ROWS, ["grade", "system"])
    names = plot.numbers.query("ring == 1")["name"].tolist()
    assert names == ["Mild", "Moderate", "Severe"]
    inner = [m for m in segments(plot._layout_of()) if not m.own["tint"]]
    light = [sum(int(m.own["color"][i : i + 2], 16) for i in (1, 3, 5)) for m in inner]
    assert light == sorted(light, reverse=True) and len(set(light)) == 3


def test_many_names_have_places_below_each_other() -> None:
    names = [f"Number {i} {LONG}" for i in range(60)]
    data = pd.DataFrame(
        {"a": ["Big"] * 2000 + ["Small"] * 60, "b": ["x"] * 2000 + names}
    )
    page = sunburst(data, ["a", "b"], combine_below=0)._layout_of()
    assert not faults(page)
    assert "".join(texts(page, "data_labels")).count("Number") == 60


@pytest.mark.parametrize("groups", [1, 3, 8, 12])
@pytest.mark.parametrize("count", [2, 3])
def test_nothing_is_cut_off_or_lies_over_another_text(groups: int, count: int) -> None:
    rng = np.random.default_rng(groups)
    first = [f"Group {i} {LONG if i == 2 else ''}".strip() for i in range(groups)]
    kinds = [LONG, "Pneumonoultramicroscopicsilicosis", "x", None]
    data = pd.DataFrame(
        {
            "a": rng.choice(first, 500), "b": rng.choice(kinds, 500),
            "c": rng.choice(["p", "q", LONG], 500),
        }
    )  # fmt: skip
    plot = sunburst(data, ["a", "b", "c"][:count], combine_below=0)
    for one in (plot, plot.font(fontsize=5), plot.font(fontsize=12).layout(width=9)):
        page = one._layout_of()
        assert not faults(page)
        beside = " ".join(t for t in texts(page, "data_labels"))
        assert beside.count("go on and on and on") >= min(groups, 8)


@pytest.mark.parametrize("more", ["", " and a longer name of this term"])
def test_a_text_within_the_rings_lies_in_its_segment(more: str) -> None:
    data = ROWS.assign(term=ROWS["term"] + more)
    page = sunburst(data, ["system", "term", "grade"], combine_below=0)._layout_of()
    middle = center(page)
    shapes = [np.column_stack([m.x, m.y]) for m in segments(page)]
    outer = max(np.hypot(*(s - middle).T).max() for s in shapes)
    texts_ = [
        t
        for t in page.texts
        if t.part == "data_labels"
        and 32 < np.hypot(*(t.corners.mean(axis=0) - middle)) < outer
    ]
    assert len([t for t in texts_ if t.rotation]) > 4
    for t in texts_:
        assert -90 <= (t.rotation + 180) % 360 - 180 <= 90  # never upside down
        assert any(MplPath(s).contains_points(t.corners).all() for s in shapes), plain(
            t.line
        )


@pytest.mark.parametrize("small", [5, 22, 60])
def test_no_line_to_a_name_runs_over_the_rings(small: int) -> None:
    names = ["x"] * 80 + ["y"] * 56 + ["z"] * 40 + [f"Sign {i}" for i in range(small)]
    data = pd.DataFrame({"a": ["Skin"] * len(names), "b": names})
    page = sunburst(data, ["a", "b"], combine_below=0)._layout_of()
    middle = center(page)
    outer = max(np.hypot(m.x - middle[0], m.y - middle[1]).max()
                for m in segments(page))  # fmt: skip
    lines = [m for m in page.marks if m.part == "lines"]
    assert len(lines) == small + 3
    part = np.linspace(0, 1, 50)[:, None]
    for m in lines:
        for one, other in pairwise(np.column_stack([m.x, m.y]) - middle):
            way = one * (1 - part) + other * part
            assert np.hypot(*way.T).min() > outer - 0.01


def test_the_largest_part_begins_at_the_top_if_the_names_have_room() -> None:
    page = sunburst(ROWS, ["system", "term"])._layout_of()
    assert rings(page)[0][0][0] == pytest.approx(0)


def test_a_small_figure_has_smaller_rings_and_whole_names() -> None:
    names = {"Red": "Application site erythema", "Pain": "Musculoskeletal pain"}
    data = ROWS.replace(names)
    plot = sunburst(data, ["system", "term"])
    small = plot.layout(width=3.5)._layout_of()
    assert small.width == pytest.approx(252) and not faults(small)
    seen = " ".join(texts(small, "data_labels"))
    assert seen.count("Musculoskeletal") == 3 and "..." not in seen
    low = plot.layout(height=2.4)._layout_of()
    assert low.height == pytest.approx(2.4 * 72) and not faults(low)


def test_one_row_and_no_rows() -> None:
    one = sunburst(ROWS.iloc[:1], ["system", "term"], unit="events")
    assert one.numbers["percent"].tolist() == [100, 100]
    assert "event" in texts(one._layout_of())
    none = sunburst(ROWS.iloc[:0], ["system", "term"], unit="events")
    assert texts(none._layout_of()) == ["No values"]
    assert "No values" in none.alt


def test_the_methods_change_what_they_name() -> None:
    plot = sunburst(ROWS, ["system", "term"], unit="events")
    svg = plot.group("Eye", color="#123456")._bytes("svg").decode()
    assert "#123456" in svg
    page = plot.group("Eye", visible=False)._layout_of()
    assert {m.group for m in segments(page)} == {"Skin", "Heart"}
    assert len([m for m in page.marks if m.part == "lines"]) == 6
    page = plot.data_labels(visible=False)._layout_of()
    assert not texts(page, "data_labels") and not page.notes
    assert not [m for m in page.marks if m.part == "lines"]
    page = plot.replace_text({"Red": "Redness", "events": "reports"})._layout_of()
    assert "reports" in texts(page) and any("Redness (" in t for t in texts(page))
    share = 100 * (ROWS["system"] == "Skin").mean()
    assert plot.alt.startswith("Rings of parts. 300 events. First ring: ")
    assert f"Skin {share:.0f}%" in plot.alt


def test_the_legend_has_a_title_if_the_column_has_a_label() -> None:
    assert "system" not in texts(sunburst(ROWS, ["system", "term"])._layout_of())
    plot = sunburst(ROWS, ["system", "term"], labels={"system": "Organ"})
    for place in ("top", "right", "bottom", "left"):
        page = plot.legend(place)._layout_of()
        assert "Organ" in texts(page, "legend") and not faults(page)


@pytest.mark.parametrize(
    ("rings", "more", "say"),
    [
        ("system", {}, "write two or three variables"),
        (["system"], {}, "write two or three variables"),
        (["system", "term", "grade", "id"], {}, "write two or three variables"),
        (["system", "system"], {}, "a variable is listed twice"),
        (["system", "trem"], {}, "Did you mean 'term'"),
        (["system", "term"], {"combine_below": 2}, "proportion from 0 to 0.5, not 2"),
        (
            ["system", "term"],
            {"combine_below": True},
            "write a proportion from 0 to 0.5",
        ),
        (["system", "term"], {"unit": 3}, "unit=: write a word"),
    ],
)
def test_a_wrong_question_says_what_to_write(rings: Any, more: Any, say: str) -> None:
    with pytest.raises(InputError, match=say):
        sunburst(ROWS, rings, **more)


def test_what_does_not_fit_the_figure_stops_with_help() -> None:
    plot = sunburst(ROWS, ["system", "term"])
    with pytest.raises(InputError, match="Did you mean 'Eye'"):
        plot.group("Eya", color="red")
    with pytest.raises(InputError, match="height="):
        plot.layout(width=3, height=1.2)._layout_of()
    with pytest.raises(InputError, match="width="):
        plot.layout(width=1.6)._layout_of()
    with pytest.raises(InputError, match="no axes"):
        plot.y_axis(label="n")
    many = ROWS.assign(term=[f"Sign {i}" for i in range(300)])
    with pytest.raises(InputError, match="combine_below= combines more"):
        sunburst(many, ["system", "term"], combine_below=0).layout(
            height=4
        )._layout_of()


def test_the_notes_count_the_small_parts_of_each_picture() -> None:
    data = pd.DataFrame({"id": range(230), "a": "Skin", "b": "Red"})
    data["arm"] = ["Drug"] * 100 + ["Placebo"] * 130
    data.loc[[0, 1, 2, 100, 101], "b"] = ["p", "q", "r", "p", "q"]
    plot = sunburst(data, ["a", "b"], id="id", by="arm", combine_below=0.02)
    first, second = (one._layout_of().notes for one in plot._pages())
    assert first == ("Other = 3 small segments with 3 subjects.",)
    assert second == ("Other = 2 small segments with 2 subjects.",)


def in_the_dark(color: Any) -> str:
    """As our website shows it in dark mode: ``invert(1) hue-rotate(180deg)``."""
    turn = np.array(
        [[-0.574, 1.43, 0.144], [0.426, 0.43, 0.144], [0.426, 1.43, -0.856]]
    )
    return to_hex(np.clip(turn @ (1 - np.array(color[:3])), 0, 1))


def contrast(one: Any, two: Any, turn: Any = lambda c: to_hex(c)) -> float:
    low, high = sorted(brightness(turn(c)) for c in (one, two))
    return (high + 0.05) / (low + 0.05)


def test_a_pattern_can_be_seen_on_its_color_also_in_dark_mode() -> None:
    from matplotlib.patches import Patch

    many = [f"Part {i}" for i in range(10)]
    data = pd.DataFrame({"a": many * 10, "b": list("xy") * 50})
    plot = sunburst(data, ["a", "b"])
    figure = drawn(plot._layout_of(), plot._looks()).figure
    found = [p for p in figure.findobj(Patch) if p.get_hatch()]
    assert len({to_hex(p.get_facecolor()) for p in found}) >= 3
    for patch in found:
        fill, line = patch.get_facecolor(), patch._hatch_color
        line = patch.get_edgecolor() if isinstance(line, str) else line
        assert contrast(fill, line) > 2.5
        assert contrast(fill, line, in_the_dark) > 2


def test_the_names_of_files_hold_each_column_of_the_group(tmp_path: Any) -> None:
    data = ROWS.assign(arm=["Drug", "Placebo"] * 150, sex=["F", "F", "M", "M"] * 75)
    plot = sunburst(data, ["system", "term"], by=["arm", "sex"], total="All")
    plot.save(tmp_path / "{sex}-{arm}.png", dpi=30)
    assert {f.stem for f in tmp_path.iterdir()} == {
        "F-Drug", "M-Drug", "F-Placebo", "M-Placebo", "F-All", "M-All",
    }  # fmt: skip
