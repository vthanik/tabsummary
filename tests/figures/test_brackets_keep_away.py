"""What a bracket keeps away from: the data, texts, reference lines, other brackets."""

import numpy as np
import pandas as pd
import pytest
from looking import faults

import tabsummary as ts
from tabsummary._errors import InputError
from tabsummary.plot._measure import plain, width

WEEKS = ["Week 4", "Week 8", "Week 12"]
DATA = pd.DataFrame([
    {"arm": arm, "week": week, "value": 10.0 + (7 * i + 3 * k + j) % 19}
    for j, week in enumerate(WEEKS) for k, arm in enumerate("ABC") for i in range(12)
])  # fmt: skip
TOP = {w: float(DATA.loc[DATA["week"] == w, "value"].max()) for w in WEEKS}


def draw(data=DATA, reference="all pairs", x="week", **words):
    plot = ts.plot.boxplot(data, "value", by="arm", x=x, **words)
    return plot.add_comparison("p-value", reference=reference)


def flat(page, part="brackets"):
    """The lines along the groups, each as left, right and height."""
    return [(s.x, s.x2, s.y) for s in page.strokes
            if s.part == part and abs(s.y - s.y2) < 0.01]  # fmt: skip


def upright(page, part="brackets"):
    return [(s.y, s.y2, s.x) for s in page.strokes
            if s.part == part and abs(s.x - s.x2) < 0.01]  # fmt: skip


@pytest.mark.parametrize("to", ["A", "all pairs"])
def test_the_lowest_bracket_stands_8_points_above_the_highest_value(to):
    """One box at each place, so the highest value below a bracket is known."""
    page = draw(reference=to).add_bracket()._layout_of()
    (plot,) = page.plots
    for i, week in enumerate(WEEKS):
        high = float(plot.at(0, TOP[week])[1])
        near = [y for a, b, y in flat(page)
                if abs((a + b) / 2 - float(plot.at(i, 0)[0])) < plot.wide / 7
                ]  # fmt: skip
        assert min(near) >= high + 8 - 0.01
        if week == "Week 4" and to == "A":
            assert min(near) < high + 30


def test_a_bracket_on_bare_boxes_stands_exactly_8_points_above():
    data = DATA[DATA["week"] == "Week 4"]
    page = draw(data, reference="A", x=None).add_bracket("A", "B")._layout_of()
    (plot,) = page.plots
    high = data.loc[data["arm"].isin(["A", "B"]), "value"].max()
    ((_, _, y),) = flat(page)
    assert y == pytest.approx(float(plot.at(0, high)[1]) + 8)


@pytest.mark.parametrize(
    "more",
    [{}, {"border": True}, {"align": "left"}, {"fontsize": 14},
     {"arrow_to": ("Week 8", 20)}],
)  # fmt: skip
@pytest.mark.parametrize("first", [True, False])
def test_a_bracket_stands_above_a_text_between_its_ends(more, first):
    def note(plot):
        plot = plot.y_axis(limits=(10, 40))
        return plot.add_text("note\nhere", x="Week 8", y=TOP["Week 8"] + 3, **more)

    plot = note(draw().add_bracket()) if first else note(draw()).add_bracket()
    page = plot._layout_of()
    assert faults(page) == []
    lines = [t for t in page.texts if plain(t.line) in ("note", "here")]
    assert len(lines) == 2
    for t in lines:
        right = t.x + width(t.line, t.font)
        over = [y for a, b, y in flat(page) if a < right and b > t.x]
        assert over and min(over) > t.y + 0.7 * t.font.size + 3


def test_the_same_at_the_right_of_horizontal_boxes():
    plot = draw(horizontal=True).add_bracket()
    plot = plot.add_text("note here", x=TOP["Week 8"] - 1, y="Week 8")
    page = plot._layout_of()
    assert faults(page) == []
    (t,) = (t for t in page.texts if plain(t.line) == "note here")
    over = [x for a, b, x in upright(page) if a < t.y + t.font.size and b > t.y]
    assert over and min(over) > t.x + width(t.line, t.font) + 3


def test_a_text_elsewhere_moves_no_bracket():
    plot = draw().add_bracket()
    away = plot.add_text("note", x="Week 4", y=11)
    assert flat(away._layout_of()) == flat(plot._layout_of())


@pytest.mark.parametrize("horizontal", [False, True])
def test_no_bracket_lies_on_a_reference_line(horizontal):
    """Wherever the line is, no bracket is nearer to it than 4 points."""
    way, which = (upright, "x") if horizontal else (flat, "y")
    near = []
    for high in np.arange(28, 46, 0.5):
        axis = {f"{which}": float(high)}
        plot = draw(horizontal=horizontal).add_bracket().add_refline(**axis)
        page = plot._layout_of()
        ((*_, line),) = way(page, "reflines")
        near += [abs(v - line) for *_, v in way(page)]
    assert min(near) >= 4 - 0.01
    assert min(near) < 12  # some stand just beside it


def ends_of(text, horizontal):
    """Where the letters of a line begin and end, away from the axis of the groups."""
    if horizontal:
        return text.x, text.x + width(text.line, text.font)
    return text.y, text.y + 0.7 * text.font.size


@pytest.mark.parametrize("to", ["A", "all pairs"])
@pytest.mark.parametrize("horizontal", [False, True])
def test_no_text_of_a_bracket_lies_on_a_reference_line(horizontal, to):
    way, which = (upright, "x") if horizontal else (flat, "y")
    for high in np.arange(28, 46, 0.5):
        plot = draw(horizontal=horizontal, reference=to).add_bracket()
        page = plot.add_refline(**{which: float(high)})._layout_of()
        ((*_, line),) = way(page, "reflines")
        texts = [t for t in page.texts if plain(t.line).startswith("p ")]
        assert len(texts) == len(way(page))
        for text in texts:
            first, last = ends_of(text, horizontal)
            assert not first - 1 < line < last + 1, (high, plain(text.line))
        assert faults(page) == []


def test_the_same_where_brackets_of_neighbor_visits_share_their_levels():
    """In a narrow figure the texts of two visits meet, so their lines are level."""
    near = []
    for high in np.arange(28, 46, 0.25):
        plot = draw().add_bracket().layout(width="62mm", height=5)
        page = plot.add_refline(y=float(high))._layout_of()
        ((*_, line),) = flat(page, "reflines")
        levels = {round(y, 2) for *_, y in flat(page)}
        assert len(levels) < len(flat(page)) / 2  # they do share them
        texts = [t for t in page.texts if plain(t.line).startswith("p ")]
        for text in texts:
            first, last = ends_of(text, horizontal=False)
            assert not first - 1 < line < last + 1, (high, plain(text.line))
            near.append(min(abs(first - line), abs(last - line)))
    assert min(near) < 6  # some lines are just beside a text


def test_a_bracket_without_a_text_needs_no_more_room_at_a_line():
    """Only 4 points, as its stroke alone."""
    near = []
    for high in np.arange(28, 46, 0.5):
        plot = draw(reference="A").add_bracket().data_labels(visible=False)
        page = plot.add_refline(y=float(high))._layout_of()
        ((*_, line),) = flat(page, "reflines")
        near += [line - y for *_, y in flat(page) if y < line]
    assert 4 - 0.01 <= min(near) < 9  # with its text it would be 11 or more


# ---- the same pair twice


def test_the_same_pair_twice_stops_in_both_directions():
    plot = draw(reference="A").add_bracket("A", "B")
    for pair in (("A", "B"), ("B", "A")):
        with pytest.raises(InputError, match=r"'[AB]' and '[AB]' have a bracket"):
            plot.add_bracket(*pair)


def test_without_names_it_adds_those_that_are_missing():
    plot, whole = draw(reference="all pairs"), draw(reference="all pairs").add_bracket()

    def places(one):
        found = [(b.panel, *sorted(b.ends)) for b in one._spec.brackets]
        assert len({*found}) == len(found)
        return {*found}

    assert places(plot.add_bracket("A", "B").add_bracket()) == places(whole)
    assert places(plot.add_bracket("B", "A").add_bracket()) == places(whole)
    assert places(plot.add_bracket(x="Week 8").add_bracket()) == places(whole)
    one = plot.add_bracket("C", "A", x="Week 4", color="red").add_bracket()
    assert places(one) == places(whole)
    assert sum(s.look["color"] == "red" for s in one._layout_of().strokes) == 3
    with pytest.raises(InputError, match="have brackets already"):
        plot.add_bracket("A", "B").add_bracket().add_bracket()


# ---- too many


def more(weeks, arms="ABCD"):
    return pd.DataFrame([
        {"arm": arm, "week": week, "value": 10.0 + (7 * i + 3 * k + j) % 19}
        for j, week in enumerate(weeks) for k, arm in enumerate(arms) for i in range(9)
    ])  # fmt: skip


def test_many_levels_give_a_warning_with_the_shorter_way():
    weeks = [f"Week {w}" for w in range(0, 32, 4)]
    plot = draw(more(weeks)).add_bracket().layout(width="89mm")
    with pytest.warns(UserWarning, match=r"brackets stand on \d+ levels") as said:
        plot._layout_of()
    (text,) = (str(w.message) for w in said)
    assert 'reference="A"' in text and '.add_bracket(x="Week 28")' in text
    turned = draw(more(weeks[-2:], "ABCDE"), horizontal=True).add_bracket()
    with pytest.warns(UserWarning, match=r'\.add_bracket\(y="Week 28"\)'):
        turned._layout_of()


def test_six_levels_are_no_warning(recwarn):
    draw(more(["Week 0"]), x=None).add_bracket()._layout_of()
    draw().add_bracket()._layout_of()
    assert not recwarn.list


def test_a_text_in_a_corner_on_the_line_of_a_bracket_gives_a_warning():
    """Only its line is there, beside the text of the bracket."""
    data = DATA[DATA["week"] == "Week 4"]
    plot = (
        draw(data, reference="A", x=None)
        .add_bracket("A", "C")
        .y_axis(limits=(10, 30.5))
    )
    plot.add_text("i", loc="upper left")._layout_of()
    with pytest.warns(UserWarning, match=r"covers part of the data \(brackets\)"):
        plot.add_text("i", loc=(0.3, 0.97))._layout_of()
