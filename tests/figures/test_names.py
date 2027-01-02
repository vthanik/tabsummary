"""The figure whose parts can be pointed at: ``plot.show(names=True)``."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
import pytest
from looking import texts

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._callouts import _places
from tabsummary.plot._nouns import COLORS, NOUNS, SAYS
from tabsummary.plot._parts import PARTS, parts_of

AREAS = ("graph_area", "layout_area", "cell", "plot_area", "data_area", "gutter")
PEOPLE = pd.DataFrame(
    {
        "months": [2, 4, 5, 9, 3, 6, 8, 12],
        "died": [1, 1, 0, 1, 1, 0, 1, 0],
        "arm": ["Placebo"] * 4 + ["Drug"] * 4,
        "weight": [60, 71, 66, 82, 75, 91, 58, 69],
    }
)
MEANS = pd.DataFrame(
    {
        "week": [0, 4, 8] * 2, "arm": ["Placebo"] * 3 + ["Drug"] * 3,
        "mean": [50, 48, 47, 50, 41, 35], "low": [46, 44, 43, 46, 37, 31],
        "high": [54, 52, 51, 54, 45, 39], "n": [80, 78, 70, 80, 79, 75],
    }
)  # fmt: skip
ROWS = pd.DataFrame(
    {
        "part": ["All", "Women", "Men"], "hr": [0.6, 0.5, 0.8],
        "low": [0.4, 0.3, 0.5], "high": [0.9, 0.9, 1.4],
    }
)  # fmt: skip
EVENTS = pd.DataFrame({"id": [0, 4, 5, 6, 7], "term": ["Rash", "Cough"] * 2 + ["Rash"]})


def curves():
    return ts.plot.survival(
        PEOPLE, time="months", event={"died": 1}, by="arm"
    ).add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")


FIGURES = {
    "survival": lambda: curves().add_refline(x=6, label="Half a year"),
    "cumulative_incidence": lambda: ts.plot.cumulative_incidence(
        PEOPLE,
        time="months",
        event={"died": 1},
        competing={"died": 0},
        by="arm",
        times=6,
        time_unit="months",
    ),
    "hazard": lambda: ts.plot.hazard(
        PEOPLE, time="months", event={"died": 1}, by="arm", width=6
    ),
    "boxplot": lambda: ts.plot.boxplot(PEOPLE, "weight", by="arm"),
    "histogram": lambda: ts.plot.histogram(PEOPLE, "weight", by="arm", curve="normal"),
    "pairs": lambda: ts.plot.pairs(PEOPLE, ["months", "died", "weight"], by="arm"),
    "missing": lambda: ts.plot.missing(
        PEOPLE.assign(weight=PEOPLE["weight"].where(PEOPLE["weight"] > 60)),
        ["months", "weight"],
        by="arm",
    ),
    "ecdf": lambda: ts.plot.ecdf(PEOPLE, "weight", by="arm", at={"Heavy": 80}),
    "forest": lambda: ts.plot.forest(
        ROWS, label="part", estimate="hr", conf_low="low", conf_high="high"
    ),
    "dots": lambda: ts.plot.dots(
        EVENTS,
        "term",
        id="id",
        by="arm",
        subject_data=PEOPLE.assign(id=range(8)),
    ).add_comparison("difference (ci)", reference="Placebo"),
    "radar": lambda: ts.plot.radar(
        EVENTS.assign(term=["Rash", "Cough", "Rash", "Pain", "Cough"]),
        "term",
        id="id",
        by="arm",
        subject_data=PEOPLE.assign(id=range(8)),
    ),
    "heatmap": lambda: ts.plot.heatmap(PEOPLE, "weight", rows="arm", columns="died"),
    "figure": lambda: (
        ts.plot.Figure(MEANS, x="week", by="arm")
        .add_line(y="mean", low="low", high="high", marker=True)
        .add_table(text="n")
    ),
}


def pieces(svg: str, **want: str) -> list[str]:
    """The opening tags of the pieces that have all these attributes."""
    return [
        tag for tag in re.findall(r"<g data-part=[^>]*>", svg)
        if all(f'data-{k}="{v}"' in tag for k, v in want.items())
    ]  # fmt: skip


@pytest.mark.parametrize("name", FIGURES)
def test_each_program_in_the_panel_changes_the_figure(name):
    plot = FIGURES[name]()
    names, before = plot.show(names=True), plot._bytes("svg")
    assert len(names._items) >= 10
    for item in names._items:
        if not item.code:  # an area that no method changes
            assert item.key in AREAS
            continue
        new = eval(f"plot.{item.code}", {"plot": plot})
        after = new._bytes("svg")
        assert after != before, item.code


@pytest.mark.parametrize("name", FIGURES)
def test_every_piece_of_the_drawing_has_a_name_to_choose(name):
    names = FIGURES[name]().show(names=True)
    keys = {i.key for i in names._items if not i.drawing}
    drawn = set(re.findall(r'<g data-part="(\w+)"', names._svg))
    assert drawn and drawn <= keys
    assert keys - drawn <= {"x_axis", "y_axis", "group", *AREAS}
    # What is not shown yet has a drawing of its own, and there it is seen.
    for item in names._items:
        if item.drawing:
            assert item.key not in drawn and pieces(item.drawing, part=item.key)


def test_a_group_and_an_axis_know_all_that_is_theirs():
    svg = curves().legend("bottom").bands().show(names=True)._svg
    for part in ("lines", "bands", "legend", "axis_table", "add_stats"):
        assert pieces(svg, part=part, group="Drug"), part
    assert len(pieces(svg, part="axis_table", group="Drug")) == 1 + len(
        pieces(svg, part="tick_labels", axis="x")
    )
    for axis in "xy":
        for part in ("axis_labels", "tick_labels", "axis_lines"):
            assert pieces(svg, part=part, axis=axis), (part, axis)


def test_nothing_is_written_over_the_figure():
    plot = curves()
    letters = re.findall(r"<text[^>]*>([^<]*)</text>", plot.show(names=True)._svg)
    assert sorted(letters) == sorted(texts(plot._layout_of()))


def test_a_rule_of_the_drawing_does_not_reach_the_page_around_it():
    """matplotlib writes a rule for ``*`` into each SVG: it hit the whole notebook."""
    page = curves().show(names=True)._repr_html_()
    (style,) = re.findall(r"<style[^>]*>(.*?)</style>", page, flags=re.S)
    plain = re.sub(r"/\*.*?\*/|@\w+[^{]*\{", "", style, flags=re.S)
    for rule in re.findall(r"([^{}]+)\{", plain):
        for one in rule.split(","):
            assert ".ts-" in one, one


def test_the_bar_has_the_line_to_copy_and_the_words_stand_below():
    """A long list of words would make the bar as high as the window."""
    names = curves().show(names=True)
    page = names._repr_html_()
    assert '<div class="ts-parts-words">' in page
    bar, words = page.split('<div class="ts-parts-about"')[1].split(
        '<div class="ts-parts-words">'
    )
    assert "<dl>" not in bar and "<button" not in words
    for item in names._items:
        line = html.escape(f"plot = plot.{item.code}", quote=False)
        assert (f"<code>{line}</code>" in bar) == bool(item.code), item.key
        assert (f'<section data-key="{item.key}"' in words) == bool(item.words)
    (style,) = re.findall(r"<style>(.*?)</style>", page, flags=re.S)
    assert "pre-wrap" not in style and "anywhere" not in style


def test_names_with_signs_of_html_stay_text():
    odd = PEOPLE.assign(arm=PEOPLE["arm"].replace("Drug", '<b>"5" & more'))
    plot = ts.plot.survival(odd, time="months", event={"died": 1}, by="arm")
    page = plot.group('<b>"5" & more', color="red").show(names=True)._repr_html_()
    assert "<b>&quot;" not in page and '<b>"' not in page


def test_it_is_saved_as_a_page_and_says_so(tmp_path):
    names = curves().show(names=True)
    path = tmp_path / "parts.html"
    assert names.save(path) is names
    page = path.read_text(encoding="utf-8")
    assert page.startswith("<!doctype html>") and "http" not in re.sub(
        r"http://www\.w3\.org/\S+", "", page
    )
    with pytest.raises(InputError, match=r"must end in \.html.* or in \.svg"):
        names.save(tmp_path / "parts.png")
    assert ".legend" in repr(names) and "Not shown yet" in repr(names)


def test_a_legend_below_or_above_stands_in_the_middle():
    for loc in ("bottom", "top"):
        page = (
            curves()
            .add_stats(visible=False)
            .censored(visible=False)
            .legend(loc)
            ._layout_of()
        )
        (plot,) = page.plots
        ends = [k.x for k in page.keys] + [
            float(t.corners[:, 0].max()) for t in page.texts if t.part == "legend"
        ]
        middle = (min(ends) + max(ends)) / 2
        assert abs(middle - (plot.left + plot.wide / 2)) < 3, loc


def test_every_part_has_its_usual_noun_and_a_sentence():
    axes = {"x_axis", "y_axis", "x2_axis", "y2_axis"}
    known = {*PARTS, *AREAS, *axes, "group"}
    assert set(NOUNS) == known
    for noun in NOUNS.values():
        assert noun.name[0].isupper() and noun.says.endswith(".")
        assert not re.search("SAS|ggplot2|matplotlib|R users", noun.says), noun.name


def test_a_part_is_explained_as_this_figure_uses_it():
    people = pd.DataFrame({"arm": ["A", "B", "B"]})
    flow = repr(
        ts.plot.flow(people, one_row_per_subject=True, by="arm").show(names=True)
    )
    assert "quartile" not in flow and "in the boxes" in flow
    assert "quartile" in repr(FIGURES["boxplot"]().show(names=True))
    for figure, says in SAYS.items():
        assert says.keys() - {"group"} <= parts_of(figure).keys(), figure


def test_the_areas_lie_in_each_other_as_the_books_draw_them():
    plot = ts.plot.survival(
        PEOPLE.assign(sex=["Women", "Men"] * 4), time="months", event={"died": 1},
        by="arm", panels="sex",
    ).title("Overall survival")  # fmt: skip
    page = plot._layout_of()
    names = {i.key: i.boxes for i in plot.show(names=True)._items}
    (graph,), (layout,), (cell,) = (
        names[k] for k in ("graph_area", "layout_area", "cell")
    )
    assert graph == (0, 0, page.width, page.height)

    def holds(out, one):
        return all(
            o <= i + 0.01 and i + iw <= o + ow + 0.01
            for o, ow, i, iw in ((out[0], out[2], one[0], one[2]),
                                 (out[1], out[3], one[1], one[3]))
        )  # fmt: skip

    assert holds(graph, layout) and holds(layout, cell)
    first, second = names["plot_area"]
    assert holds(cell, first) and not holds(cell, second)
    assert all(map(holds, names["plot_area"], names["data_area"]))
    # The gutter fills the gap, and only that.
    (gap,) = names["gutter"]
    assert gap[0] == pytest.approx(first[0] + first[2])
    assert gap[0] + gap[2] == pytest.approx(second[0])
    title = next(t for t in page.texts if t.part == "title")
    assert page.height - title.y < layout[1]


# ---- the names around the figure


def names_around(named: str) -> list[tuple[str, list[float], list[float]]]:
    """Of each name: its key, its box, and its line from the box to the dot."""
    number = r"(-?[\d.]+)"
    found = re.findall(
        rf'data-key="(\w+)"><path d="M{number} {number}L{number} {number}"/>.*?'
        rf'<rect x="{number}" y="{number}" width="{number}" height="{number}"',
        named,
    )
    return [(f[0], [*map(float, f[5:])], [*map(float, f[1:5])]) for f in found]


@pytest.mark.parametrize("name", FIGURES)
def test_each_part_has_its_name_beside_the_figure(name):
    plot = FIGURES[name]()
    names, page = plot.show(names=True), plot._layout_of()
    around = names_around(names._named)
    assert sorted(k for k, *_ in around) == sorted(
        i.key for i in names._items if not i.drawing
    )
    for i, (key, (x, y, w, h), (*_, dot_x, dot_y)) in enumerate(around):
        # The box is outside, the dot is in the figure.
        assert x + w < 0 or x > page.width or y + h < 0 or y > page.height, key
        assert -2 <= dot_x <= page.width + 2 and -2 <= dot_y <= page.height + 2, key
        for other, (a, b, c, d), _ in around[i + 1 :]:
            assert x + w < a or a + c < x or y + h < b or b + d < y, (key, other)


@pytest.mark.parametrize("name", FIGURES)
def test_the_lines_to_the_names_do_not_cross(name):
    lines = [
        (k, way) for k, _, way in names_around(FIGURES[name]().show(names=True)._named)
    ]

    def side(a, b, p):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])

    for i, (one, (*a, c, d)) in enumerate(lines):
        for other, (*e, g, h) in lines[i + 1 :]:
            b, f = (c, d), (g, h)
            apart = side(a, b, e) * side(a, b, f) >= 0
            assert apart or side(e, f, a) * side(e, f, b) >= 0, (one, other)


def test_the_dot_of_a_symbol_is_beside_it():
    page = FIGURES["figure"]()._layout_of()
    (plot,) = page.plots
    at = [
        plot.at(x, y) for m in plot.marks if m.part == "points"
        for x, y in zip(m.x, m.y, strict=True)
    ]  # fmt: skip
    named = FIGURES["figure"]().show(names=True)._named
    (way,) = [way for key, _, way in names_around(named) if key == "points"]
    x, y = way[2], page.height - way[3]
    assert 5 < min(((x - a) ** 2 + (y - b) ** 2) ** 0.5 for a, b in at) < 8


def dots(plot) -> dict[str, tuple[float, float]]:
    """Where the dot of each name stands, in points from the lower left."""
    high = plot._layout_of().height
    around = names_around(plot.show(names=True)._named)
    return {key: (way[2], high - way[3]) for key, _, way in around}


def places(plot, key, group="") -> tuple[np.ndarray, np.ndarray]:
    """All places that a dot may take, from the lower left, and what is against each."""
    page = plot._layout_of()
    at, against = _places(page, key, {}, group)
    return np.abs([0, page.height] - at), against


def off_a_line(dot, line) -> float:
    a, b = np.array([line.x, line.y]), np.array([line.x2, line.y2])
    t = np.clip(np.dot(dot - a, b - a) / np.dot(b - a, b - a), 0, 1)
    return float(np.hypot(*(a + t * (b - a) - dot)))


@pytest.mark.parametrize("name", FIGURES)
def test_each_dot_of_a_line_or_a_text_is_nearest_to_its_own(name):
    plot = FIGURES[name]()
    page, at = plot._layout_of(), dots(plot)
    for key, dot in at.items():
        own = [off_a_line(dot, s) for s in page.strokes if s.part == key]
        for ring in [m for m in page.plots[0].marks if m.part == key == "grid"]:
            plot = page.plots[0]  # a radar plot
            middle = plot.left + plot.wide / 2, plot.bottom + plot.high / 2
            radius = np.ptp(ring.y) / 2
            own.append(abs(np.hypot(*(dot - np.array(middle))) - radius))
        if own:
            assert min(own) < 1, key

        def off(text, dot=dot):
            low, high = text.corners.min(axis=0), text.corners.max(axis=0)
            return np.hypot(*np.maximum(0, np.maximum(low - dot, dot - high)))

        mine = [off(t) for t in page.texts if t.part == key]
        others = [off(t) for t in page.texts if t.part != key]
        shapes = ("legend", "boxes", "points", "censored", "colorbar")
        if mine and not own and key not in shapes:
            assert min(mine) < 4 and min(mine) < min(others), key


@pytest.mark.parametrize("border", [False, True])
def test_the_dot_of_an_axis_is_on_its_line_and_not_at_a_number(border):
    plot = FIGURES["figure"]().borders(visible=border)
    (area,), at = plot._layout_of().plots, dots(plot)
    assert at["y_axis"][0] == pytest.approx(area.left, abs=0.1)
    assert at["x_axis"][1] == pytest.approx(area.bottom, abs=0.1)
    x, y = at["axis_lines"]
    assert min(abs(x - area.left), abs(y - area.bottom)) < 0.1
    if not border:  # at an end, and at no tick between
        for key, n, start, long in (
            ("x_axis", 0, area.left, area.wide), ("y_axis", 1, area.bottom, area.high)
        ):  # fmt: skip
            along = (places(plot, key)[0][:, n] - start) / long
            assert len(along) and (np.minimum(along, 1 - along) < 0.1).all()


def test_the_dot_of_an_arrow_is_between_the_boxes():
    why = [None, "Screening failure", None, None, None]
    people = pd.DataFrame({"arm": ["A", None, "B", "A", "B"], "why": why})
    plot = ts.plot.flow(people, one_row_per_subject=True, by="arm", excluded="why")
    page = plot._layout_of()
    at, _ = places(plot, "arrows")
    assert len(at)
    for box in page.boxes:
        x, y = at.T
        level = (box.x <= x) & (x <= box.x + box.w)
        assert not (level & (box.y - 2 <= y) & (y <= box.y + box.h + 2)).any()


def test_a_place_near_another_part_has_much_against_it():
    plot = FIGURES["figure"]()
    (area,) = plot._layout_of().plots
    points = [m for m in area.marks if m.part == "points"]
    signs = np.array([
        area.at(x, y) for m in points for x, y in zip(m.x, m.y, strict=True)
    ]).reshape(-1, 2)  # fmt: skip
    at, against = places(plot, "lines")
    off = np.hypot(*np.moveaxis(at[:, None] - signs, -1, 0)).min(axis=1)
    assert (off < 5).any() and (off > 12).any()
    assert against[off < 5].min() >= 250 > against[off > 12].min()


def test_the_dot_of_a_legend_is_near_a_sample_that_is_only_a_symbol():
    plot = ts.plot.Figure(MEANS, x="week", by="arm").add_points(y="mean")
    for key, (x, _) in zip(
        plot._layout_of().keys, places(plot, "legend")[0], strict=True
    ):
        assert 5 < key.x + key.size / 2 - x < 7


def test_no_line_runs_over_the_dot_of_another_name():
    for name, make in FIGURES.items():
        lines = names_around(make().show(names=True)._named)
        for one, _, (*a, c, d) in lines:
            a, b = np.array(a), np.array([c, d])
            for other, _, (*_, x, y) in lines:
                if other != one:
                    t = np.clip(np.dot([x, y] - a, b - a) / np.dot(b - a, b - a), 0, 1)
                    gap = np.hypot(*(a + t * (b - a) - [x, y]))
                    assert gap > 4, (name, one, other)


def test_the_place_of_the_statistics_is_said_with_loc():
    with pytest.raises(InputError, match="loc='lower left'"):
        curves().add_stats("lower left")


def test_the_names_are_saved_as_a_vector_image(tmp_path):
    names = curves().show(names=True)
    names.save(path := tmp_path / "parts.svg")
    root = ET.parse(path).getroot()  # other programs read it as XML
    assert root.tag.endswith("svg")
    said = {
        "".join(t.itertext()) for t in root.iter("{http://www.w3.org/2000/svg}text")
    }
    assert {".legend", ".axis_table", "Plot area", "Placebo"} <= said
    # Word and drawing programs do not know the two colors of a web page.
    assert "light-dark" not in path.read_text(encoding="utf-8")
    assert not list(root.iter("{http://www.w3.org/2000/svg}image"))


def with_bracket():
    plot = ts.plot.boxplot(PEOPLE, "weight", by="arm")
    return plot.add_bracket("Placebo", "Drug", text="n.s.")


def test_every_part_that_is_drawn_is_a_method():
    for part in PARTS:
        assert callable(getattr(ts.plot.Figure, part)), part
    red = with_bracket().brackets(color="red", linewidth=2)
    page = red._layout_of()
    looks = [line.look for line in page.strokes if line.part == "brackets"]
    assert looks and all(look["color"] == "red" for look in looks)
    names = with_bracket().show(names=True)
    assert "brackets" in {key for key, *_ in names_around(names._named)}


def test_a_part_outside_the_range_can_still_be_chosen():
    """Its name has no place beside the figure, so it stands in the list."""
    odd = pd.DataFrame({"weight": [60, 61, 62, 63, 64, 65, 200], "arm": ["A"] * 7})
    plot = ts.plot.boxplot(odd, "weight", by="arm").y_axis(limits=(58, 70))
    names = plot.show(names=True)
    assert "outliers" in {i.key for i in names._items}
    assert "outliers" not in {key for key, *_ in names_around(names._named)}
    seen = names._repr_html_().split("Not seen in this figure")[1]
    assert 'value="outliers"' in seen.split("</fieldset>")[0]


def test_the_dot_of_the_censored_is_at_a_mark_of_a_curve():
    plot = curves()
    (area,), at = plot._layout_of().plots, dots(plot)["censored"]
    marks = [np.column_stack(area.at(m.x, m.y)) for m in area.marks
             if m.part == "censored"]  # fmt: skip
    assert (
        np.hypot(*(np.concatenate(marks) - at).T).min() < 7.5
    )  # beside a mark, never on it


def test_the_printed_names_come_in_two_groups_with_short_lines():
    data = pd.DataFrame({"x": [1, 2, 3], "y": [1, 3, 2]})
    text = repr(ts.plot.Figure(data, x="x").add_line(y="y").show(names=True))
    seen, hidden = text.split("\nNot shown yet\n")
    assert "\nIn this figure\n" in seen
    assert "  .x_axis" in seen
    assert "  .border" in hidden
    assert max(map(len, text.splitlines())) <= 88
    assert "``" not in text


def test_the_keys_keep_the_figure_in_view() -> None:
    """Only the rules for it: no test of this package has a browser.

    The list for the keys is hidden. At the top of the page, and not below the figure,
    it takes the page there when it gets the focus. Then the chosen name is scrolled to.
    """
    page = ts.plot.boxplot(PEOPLE, "weight").show(names=True)._repr_html_()
    keys, narrow = re.findall(r"\.ts-parts-keys \{([^}]*)\}", page)
    assert "position: static" in narrow
    assert {"position: absolute", "top: 0"} <= {s.strip() for s in keys.split(";")}
    assert page.count('if (input.matches(":focus-visible")) reveal();') == 2


def test_each_name_has_the_color_of_its_part(tmp_path):
    """All names were blue, as the first group, so a line to a name looked like data."""
    shown = curves().show(names=True)
    page = shown._repr_html_()
    shown.save(tmp_path / "names.svg")
    file = (tmp_path / "names.svg").read_text("utf-8")
    keys = {*re.findall(r'class="ts-name(?: ts-place)?" data-key="(\w+)"', page)}
    assert {"lines", "grid", "axis_lines"} <= keys
    for key in keys:
        color = COLORS[key]
        assert f'.ts-name[data-key="{key}"]{{--main:light-dark({color},' in page, key
        assert f'[data-key="{key}"] circle {{ fill: {color}; }}' in file, key


def test_every_part_has_a_color():
    assert {*NOUNS} == {*COLORS}


def css(name):
    from importlib.resources import files

    return (files("tabsummary.plot") / name).read_text("utf-8")


def test_on_a_narrow_page_the_names_stand_in_a_list():
    """The figure is so small there that nobody can read the names beside it."""
    narrow = css("parts.css").partition("@container (max-width: 35rem) {")[2]
    (rule,) = re.findall(r"\.ts-parts\[data-on\] \.ts-parts-keys \{([^}]*)\}", narrow)
    said = {*(one.strip() for one in rule.split(";"))}
    for one in ("position: static", "width: auto", "height: auto", "clip-path: none"):
        assert one in said
    shown = FIGURES["boxplot"]().show(names=True)._repr_html_()
    assert shown.index("<figure") < shown.index("ts-parts-keys>")


def test_a_choice_is_read_aloud_and_a_tap_does_not_move_the_page():
    shown = FIGURES["boxplot"]().show(names=True)._repr_html_()
    assert '<div class="ts-parts-about" aria-live="polite">' in shown
    script = css("parts.js")
    change = script[script.index('"change", () => {') :].partition("});")[0]
    assert 'if (input.matches(":focus-visible")) reveal();' in change
    assert "scroll-margin-block: 12rem" in css("parts.css")
