"""``legend=``: a position by words or numbers, columns and rows."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(40),
        "arm": ["Placebo", "Low", "High", "Highest dose"] * 10,
        "week": [0, 0, 0, 0, 4, 4, 4, 4] * 5,
        "value": [i % 7 + 0.5 for i in range(40)],
    }
)


def draw(legend: Any, **more: Any) -> Any:
    words: dict[str, Any] = {
        "time": "week",
        "by": "arm",
        "id": "id",
        "numbers_below": False,
    }
    plot = ts.plot.means(PEOPLE, "value", legend=legend, **{**words, **more})
    plot.figure.draw_without_rendering()
    return plot


def places(plot: Any) -> tuple[list[Any], Any]:
    """The box of each legend text, and of the plot. In points."""
    page, dots = plot.figure, 72 / plot.figure.dpi
    texts = [
        t.get_window_extent()
        for t in page.texts
        if any(t.get_text().startswith(a) for a in PEOPLE.arm.unique())
    ]
    boxes = [(t.x0 * dots, t.y0 * dots, t.x1 * dots, t.y1 * dots) for t in texts]
    axis = page.axes[0].get_window_extent()
    return boxes, tuple(v * dots for v in (axis.x0, axis.y0, axis.x1, axis.y1))


def ends(plot: Any) -> tuple[Any, Any]:
    boxes, axis = places(plot)
    assert len(boxes) == 4
    x0, y0, x1, y1 = zip(*boxes, strict=True)
    return (min(x0), min(y0), max(x1), max(y1)), axis


@pytest.mark.parametrize("side", ["top", "bottom"])
def test_a_second_word_aligns_the_legend_above_or_below_the_plot(side: str) -> None:
    at = {}
    for end in ("left", "center", "right"):
        words = side if end == "center" else f"{side} {end}"
        box, axis = ends(draw({"position": words, "columns": 2}))
        assert box[1] > axis[3] if side == "top" else box[3] < axis[1]
        at[end] = box
        if end == "left":
            assert box[0] == pytest.approx(axis[0] + 26 + 5, abs=2)  # the sample first
        if end == "right":
            assert box[2] == pytest.approx(axis[2], abs=3)
    assert at["left"][0] < at["center"][0] < at["right"][0]
    middle = (at["left"][0] + at["right"][0]) / 2
    assert at["center"][0] == pytest.approx(middle, abs=0.5)


@pytest.mark.parametrize("side", ["left", "right"])
def test_a_legend_beside_the_plot_starts_at_the_top_the_center_or_the_bottom(
    side: str,
) -> None:
    at = {}
    for end in ("top", "center", "bottom"):
        box, axis = ends(draw(f"{side} {end}"))
        assert box[0] > axis[2] if side == "right" else box[2] < axis[0]
        at[end] = box
        if end == "center":
            assert (box[1] + box[3]) / 2 == pytest.approx(
                (axis[1] + axis[3]) / 2, abs=2
            )
        if end == "bottom":
            assert box[1] == pytest.approx(axis[1], abs=4)
    assert at["top"][3] > at["center"][3] > at["bottom"][3]
    assert ends(draw(side))[0] == at["top"]


WORDS = {
    "bottom left": (0, 0), "bottom": (0.5, 0), "bottom right": (1, 0),
    "left": (0, 0.5), "center": (0.5, 0.5), "right": (1, 0.5),
    "top left": (0, 1), "top": (0.5, 1), "top right": (1, 1),
}  # fmt: skip


@pytest.mark.parametrize("word", WORDS)
def test_a_word_and_its_two_numbers_are_the_same_place_inside(word: str) -> None:
    by_word, axis = ends(draw({"position": word, "inside": True, "columns": 1}))
    by_number, _ = ends(draw({"position": WORDS[word], "columns": 1}))
    assert by_word == by_number
    x, y = WORDS[word]
    left, low = by_word[0] - 26 - 5 - axis[0], by_word[1] - axis[1]
    right, high = axis[2] - by_word[2], axis[3] - by_word[3]
    assert min(left, low, right, high) > 0
    for end, before, after in ((x, left, right), (y, low, high)):
        if end == 0.5:
            assert before == pytest.approx(after, abs=2)
        else:
            assert (before if end == 0 else after) == pytest.approx(6, abs=4)


def test_columns_and_rows_arrange_the_entries() -> None:
    def lines(legend: Any) -> tuple[int, int]:
        boxes, _ = places(draw(legend))
        return len({round(b[0]) for b in boxes}), len({round(b[1]) for b in boxes})

    assert lines({"columns": 1}) == (1, 4)
    assert lines({"columns": 2}) == (2, 2)
    assert lines({"columns": 3}) == (3, 2)
    assert lines({"rows": 1}) == (4, 1)
    assert lines({"rows": 2}) == (2, 2)
    assert lines({"position": "right", "columns": 2}) == (2, 2)
    assert lines("right") == (1, 4)
    assert lines({"inside": True}) == (1, 4)


def test_a_border_is_drawn_around_all_entries() -> None:
    plot = draw({"position": "top left", "columns": 2, "border": True})
    (box,) = [a for a in plot.figure.patches if a is not plot.figure.patch] or [
        a for a in plot.figure.artists if hasattr(a, "get_edgecolor")
    ]
    assert box.get_edgecolor()[3] > 0
    out, dots = box.get_window_extent(), 72 / plot.figure.dpi
    texts, _ = ends(plot)
    assert out.x0 * dots < texts[0] - 26
    assert out.x1 * dots > texts[2]
    assert out.y0 * dots < texts[1]
    assert out.y1 * dots > texts[3]


@pytest.mark.parametrize(
    ("legend", "text"),
    [
        ("middle", "is not a position"),
        ("top rigth", "Did you mean 'top right'"),
        ("center", "inside the plot"),
        ({"place": "top"}, "'place' is not known"),
        ({"columns": 0}, "whole number from 1"),
        ({"columns": True}, "whole number from 1"),
        ({"columns": 1, "rows": 1}, "not both"),
        ({"position": (2, 0)}, "two numbers from 0"),
        ({"position": (0, 0), "inside": False}, "place inside the plot"),
        ({"inside": "yes"}, "True or False"),
        (3, "write a position"),
        ({"rows": 1, "position": "right"}, "Write fewer columns"),
    ],
)
def test_a_mistake_stops_with_help(legend: Any, text: str) -> None:
    long = {"levels": {"arm": {f"{a} with a long name": a for a in PEOPLE.arm[:4]}}}
    more = long if text == "Write fewer columns" else {}
    with pytest.raises(ts.InputError, match=text):
        draw(legend, size=(4, 3) if more else None, **more)


def test_a_legend_larger_than_the_plot_stops_with_help() -> None:
    with pytest.raises(ts.InputError, match="larger than the plot"):
        draw({"inside": True, "columns": 1}, size=(2.4, 1.3))


def test_a_legend_with_numbers_has_one_row_for_each_group() -> None:
    def curve(**more: Any) -> Any:
        return ts.plot.survival(
            PEOPLE, time="value", event={"week": 4}, by="arm", id="id", **more
        )

    curve(legend={"position": "top right", "inside": True, "columns": 1})
    with pytest.raises(ts.InputError, match="legend_numbers=False"):
        curve(legend={"columns": 2})
    curve(legend={"columns": 2}, legend_numbers=False)


@pytest.mark.parametrize("legend", ["left", {"position": (0, 0)}, {"rows": 1}])
def test_every_way_can_be_saved(legend: Any, tmp_path: Any) -> None:
    file = tmp_path / "figure.png"
    draw(legend).save(file)
    assert file.stat().st_size > 5000


def blocks(plot: Any) -> list[tuple[str, tuple[str, ...], bool]]:
    """Title, headings, and whether a single block shows its title."""
    return [(s.title, s.heads, s.named) for s in plot.figure.sections]


def printed(plot: Any) -> list[str]:
    plot.figure.draw_without_rendering()
    return [t.get_text() for t in plot.figure.texts]


def test_the_legend_gets_a_title_together_with_a_position() -> None:
    plain = draw("top right")
    titled = draw({"position": "top right", "title": "Treatment"})
    assert "Treatment" not in printed(plain)
    assert "Treatment" in printed(titled)
    assert ends(titled)[0][1] > ends(titled)[1][3]  # still above the plot


@pytest.mark.parametrize("nothing", ["", None])
def test_an_empty_title_removes_the_one_of_the_first_block(nothing: Any) -> None:
    people = PEOPLE.assign(day=range(1, 41), base=range(40), seen=[5, None] * 20)
    words: dict[str, Any] = {"id": "id", "bars": "day"}
    words |= {"color": "arm", "marks": {"Seen": {"day": "seen"}}}
    before = ts.plot.swimmer(people.head(12), **words)
    assert [b[0] for b in blocks(before)] == ["arm", "Events"]
    after = ts.plot.swimmer(people.head(12), **words, legend={"title": nothing})
    assert [b[0] for b in blocks(after)] == ["", "Events"]
    assert "arm" not in printed(after)
    new = {"title": "Treatment"}
    after = ts.plot.swimmer(people.head(12), **words, legend=new)
    assert [b[0] for b in blocks(after)] == ["Treatment", "Events"]


def test_the_title_wins_over_labels_and_texts_changes_it_last() -> None:
    more: dict[str, Any] = {"labels": {"arm": "Arm", "Treatment": "No"}}
    assert "Treatment" in printed(draw({"title": "Treatment"}, **more))
    last = draw({"title": "Treatment"}, texts={"Treatment": "Group"})
    assert "Group" in printed(last)
    assert "Treatment" not in printed(last)


def survival(**words: Any) -> Any:
    people = PEOPLE.assign(
        time=range(1, 41), event=[1, 0, 1, 1, 0] * 8, sex=["F"] * 20 + ["M"] * 20
    )
    return ts.plot.survival(
        people, time="time", event={"event": 1}, id="id", by="arm", **words
    )


def test_in_a_legend_with_numbers_the_title_heads_the_names() -> None:
    (one,) = [b for b in blocks(survival(legend={"title": "Treatment"})) if b[1]]
    assert one[1][0] == "Treatment"
    assert len(one[1]) > 1


@pytest.mark.parametrize("numbers", [None, False])
def test_the_names_of_panels_stay_beside_the_title(numbers: Any) -> None:
    said = {} if numbers is None else {"legend_numbers": numbers}
    plot = survival(panels="sex", legend={"title": "Treatment"}, **said)
    found = [b for b in blocks(plot) if b[0]]
    assert [b[0] for b in found] == ["F", "M"]
    assert [b[1][0] for b in found] == ["Treatment", "Treatment"]
    plot = survival(panels="sex", legend={"title": ""}, **said)
    assert [b[0] for b in blocks(plot) if b[0]] == ["F", "M"]


def test_a_title_is_a_text_and_needs_a_legend() -> None:
    with pytest.raises(ts.InputError, match=r'"title" is a text, .* not 3'):
        draw({"title": 3})
    with pytest.raises(ts.InputError, match="has no legend"):
        ts.plot.boxplot(PEOPLE, "value", by="arm", legend={"title": "Treatment"})
