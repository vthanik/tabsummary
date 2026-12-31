"""Each word of a method changes the picture, or an error says why it cannot.

What no test here sees: a figure without data for one of its parts, such as a box plot
without outliers.
"""

from __future__ import annotations

from typing import Any

import pytest
from looking import texts
from test_every_figure import FIGURES, OTHERS, PEOPLE

import tabsummary as ts
from tabsummary import InputError
from tabsummary.plot._parts import PARTS

WORDS = {
    "color": ("#ff00ff",), "alpha": (0.3,), "linewidth": (4, 0.4),
    "linestyle": ("dashdot",), "marker": ("star", "open square"),
    "markersize": (12,), "hatch": ("//", "xx"), "edgecolor": ("#ff00ff",),
}  # fmt: skip
SHOWN_LATER = {
    ("boxplot", "points"), ("cumulative_incidence", "censored"), ("lines", "points"),
    ("spider", "points"),
}  # fmt: skip
"""Symbols that a figure draws only when their method is called."""
WITHOUT = {"heatmap", "profile", "swimmer", "timeline", "upset"}


def picture(plot):
    return [page._bytes("png", 80) for page in plot._pages()]


@pytest.mark.parametrize("name", [*FIGURES, *OTHERS])
def test_no_word_is_silent(name):
    plot = {**FIGURES, **OTHERS}[name]()
    for figure, part in SHOWN_LATER:
        plot = getattr(plot, part)() if name == figure else plot
    if name in WITHOUT:
        with pytest.raises(InputError, match="this figure has no groups"):
            plot.group("Arm B", color="red")
        return
    groups = plot._spec.groups
    group = "Arm B" if "Arm B" in groups else groups[0]
    before = picture(plot)
    worked = []
    for word, values in WORDS.items():
        try:
            every = [plot.group(group, **{word: v}) for v in values]
        except InputError as error:
            assert f"{word}=" in str(error)
            continue
        assert any(picture(one) != before for one in every), word
        worked.append(word)
    assert {"color", "alpha"} <= {*worked}


def test_a_faded_group_has_a_band_that_is_lighter_still():
    looks = FIGURES["survival"]().bands().group("Arm B", alpha=0.5)._looks()
    own = {"color": "red"}
    assert looks.look("lines", "Arm B", own=own)["alpha"] == 0.5
    assert looks.look("bands", "Arm B", own=own)["alpha"] == pytest.approx(0.08)
    assert "alpha" not in looks.look("lines", "Arm A", own=own)


def test_a_theme_is_for_many_figures_and_says_nothing():
    study = ts.plot.Theme().group("Arm B", hatch="//", marker="star", color="gray")
    assert FIGURES["survival"]().theme(study)._bytes("png", 60)


def test_the_error_names_the_method_of_the_intervals():
    with pytest.raises(InputError, match=r"\.intervals\(group=\.\.\., linewidth="):
        OTHERS["forest"]().group("A", linewidth=3)


@pytest.mark.parametrize(
    ("call", "says"),
    [
        (lambda p: p.lines(transparency=0.7), "transparency of 0.7 is alpha=0.3"),
        (lambda p: p.lines(pattern="dash"), "Write linestyle="),
        (lambda p: p.lines(thickness=2), "Write linewidth="),
        (lambda p: p.lines(lineattrs={"color": "red"}), "color=, linewidth=, line"),
        (lambda p: p.lines(linestyle=(5,)), "is not a line style"),
        (lambda p: p.lines(linestyle=(0, (5, 1))), r"Write \(5, 1\)"),
        (lambda p: p.lines(linestyle=(5, 0)), "a line and a gap by turns"),
        (lambda p: p.censored(marker="open line"), "'line' has no inside"),
        (lambda p: p.censored(marker="down"), "Did you mean 'triangle down'"),
        (lambda p: p.bands(hatch="/"), "Words are|not known"),
        (lambda p: p.censored(marker=["o"]), "is not a marker"),
        (lambda p: p.censored(marker="triangledown"), "Did you mean 'triangle down'"),
        (lambda p: p.censored(fillstyle="none"), "open circle"),
        (lambda p: p.lines(color="CX1D4E9E"), "Write '#1D4E9E'"),
        (lambda p: p.add_refline(x=[6, 12]), "one line for each call"),
        (lambda p: p.title("T", fontfamily="Arial"), r'\.font\("Arial"\)'),
        (lambda p: p.title("T", fontstyle="italic"), "markdown"),
    ],
)
def test_words_of_other_tools_lead_to_ours(call, says):
    plot = ts.plot.survival(PEOPLE, time="days", event={"end": 1}, by="arm", id="id")
    with pytest.raises(InputError, match=says):
        call(plot)


# ---- words of the other methods


def test_the_border_of_a_radar_plot_is_an_error():
    with pytest.raises(InputError, match=r"border\(\): not for a radar plot"):
        ({**FIGURES, **OTHERS})["radar"]().border(color="red")


def test_a_figure_with_one_plot_has_no_panel_headings():
    with pytest.raises(InputError, match="panels= where the figure is made"):
        FIGURES["survival"]().panel_headings(color="red")
    two = ts.plot.survival(
        PEOPLE.assign(half=PEOPLE["id"] % 2), time="days", event={"end": 1}, by="arm",
        id="id", panels="half",
    )  # fmt: skip
    assert picture(two.panel_headings(color="red")) != picture(two)


def test_an_upset_plot_without_its_bars_keeps_the_numbers():
    plot = ({**FIGURES, **OTHERS})["upset"]()
    shown, bare = plot._layout_of(), plot.bars(visible=False)._layout_of()
    assert texts(shown, "data_labels")
    assert texts(bare, "data_labels") == texts(shown, "data_labels")
    assert picture(plot.bars(visible=False)) != picture(plot)


LOOKS: dict[str, tuple[Any, ...]] = {
    "color": ("#ff00ff",), "alpha": (0.3, 0.9), "linewidth": (4,),
    "linestyle": ("dashdot", (8, 2)), "marker": ("star",), "markersize": (12,),
    "hatch": ("xx",), "edgecolor": ("#ff00ff",), "fontsize": (12,),
    "fontweight": ("bold", "normal"),
}  # fmt: skip
INNER = {
    "data": PEOPLE.head(12).assign(end=5),
    "start": "start",
    "end": "end",
    "color": "arm",
}
EVERY = {
    **FIGURES, **OTHERS,
    "bracket": lambda: FIGURES["boxplot"]().add_bracket("Arm A", "Arm B", text="p"),
    "shade": lambda: FIGURES["scatter"]().add_shading(x=(20, 25)),
    "far": lambda: FIGURES["boxplot"](
        data=PEOPLE.assign(y=PEOPLE["y"].where(PEOPLE["id"] > 2, 200))
    ),
    "lanes": lambda: ts.plot.swimmer(
        PEOPLE.head(12), "days", id="id", inner_bars=INNER, marks={"Seen": "x"}
    ),
}  # fmt: skip


def homes(part: str) -> list[str]:
    """The first two figures in which hiding the part changes the picture."""
    out = []
    for name in EVERY:
        try:
            plot = shown(EVERY[name](), part)
            hidden = getattr(plot, part)(visible=False)
        except InputError:  # this figure can have the part, with other data
            continue
        if picture(plot) != picture(hidden):
            out.append(name)
        if len(out) == 2:
            break
    return out


def shown(plot: Any, part: str) -> Any:
    if part in ("title", "footnote"):
        return getattr(plot, part)("Text")
    return getattr(plot, part)(visible=True)


@pytest.mark.parametrize("part", [p for p in PARTS if {*PARTS[p].words} & {*LOOKS}])
def test_every_word_of_a_method_changes_the_picture(part):
    here = homes(part)
    assert here
    for name in here:
        plot = shown(EVERY[name](), part)
        before = picture(plot)
        for word in {*PARTS[part].words} & {*LOOKS}:
            try:
                after = [getattr(plot, part)(**{word: v}) for v in LOOKS[word]]
            except InputError as error:  # it says why
                assert f"{word}=" in str(error) or "color" in str(error)
                continue
            assert any(picture(p) != before for p in after), (name, word)


def test_a_bracket_can_be_hidden_with_its_text_or_only_its_text():
    plot = EVERY["bracket"]()
    assert "p" in texts(plot._layout_of(), "data_labels")
    for hidden in (plot.brackets(visible=False), plot.data_labels(visible=False)):
        assert "p" not in texts(hidden._layout_of(), "data_labels")
    assert picture(plot.brackets(visible=False)) == picture(FIGURES["boxplot"]())
