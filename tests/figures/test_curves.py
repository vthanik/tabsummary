"""What a survival curve shows beside its numbers: rows below, axes, legend, texts."""

from __future__ import annotations

import pandas as pd
import pytest
import tabreport as tr
from looking import faults, texts
from test_survival_figure import PEOPLE, draw, marks, rows

import tabsummary as ts
from tabsummary import InputError


def said(plot, part=""):
    return " | ".join(texts(plot._layout_of(), part))


# ---- the rows below


def test_events_stand_in_brackets_beside_the_number_at_risk():
    apart = rows(draw().axis_table("at risk", "events"))
    risk, events = (dict((r[0], r[1:]) for r in apart[k : k + 2]) for k in (1, 4))
    plot = draw().axis_table("at risk (events)")
    assert "Number at risk (cumulative events)" in said(plot, "axis_table")
    for name, *cells in rows(plot)[1:]:
        both = zip(risk[name], events[name], strict=True)
        assert cells == [f"{a} ({b})" for a, b in both]


def test_the_headings_can_be_renamed_and_never_equal():
    plot = draw().axis_table("at risk", "events")
    new = plot.replace_text({"Number at risk": "Still followed"})
    assert "Still followed" in said(new) and "Number at risk" not in said(new)
    with pytest.raises(InputError, match="is not known"):
        draw().axis_table("at rsk")


def test_many_ticks_never_lay_the_numbers_over_each_other():
    plot = draw().axis_table("at risk (events)").x_axis(ticks="every 10")
    try:
        page = plot._layout_of()
    except InputError as error:
        assert "times=" in str(error) or "width" in str(error)
    else:
        assert faults(page) == []


@pytest.mark.parametrize("panels", [None, "sex"])
def test_names_with_two_lines_have_room(panels):
    two = {"arm": {"Placebo": "Placebo", "Drug\n54 mg": "Drug"}}
    plot = draw(levels=two, panels=panels).axis_table("at risk", "events")
    assert faults(plot._layout_of()) == []
    assert "54 mg" in said(plot, "axis_table")


def test_a_long_heading_takes_no_width_from_the_plot():
    plot = draw()
    long = plot.replace_text(
        {"Number at risk": "Subjects who are still followed at this time"}
    )
    assert long._layout_of().plots[0].left == pytest.approx(
        plot._layout_of().plots[0].left, abs=1
    )


def test_one_group_needs_no_name():
    plot = draw(by=None, levels=None).axis_table("at risk", "events")
    assert {"Number at risk", "Cumulative events"} <= {*said(plot).split(" | ")}
    assert "All" not in said(plot, "axis_table").split(" | ")


def test_names_stand_only_at_the_left_panel():
    page = draw(panels="sex")._layout_of()
    names = [
        t for t in page.texts if t.part == "axis_table" and "Number" in str(t.line)
    ]
    assert len(names) == 1


# ---- the intervals


def test_the_intervals_say_what_they_are_and_what_is_missing():
    plot = draw(time_unit="days").error_bars(times=[60, 120])
    assert "Vertical bars = 95% CI at 60 and 120 days." in plot.notes
    few = PEOPLE[(PEOPLE["arm"] == "Drug") | (PEOPLE["days"] < 100)]
    lost = draw(few, time_unit="days").error_bars(times=[224])
    assert [m.group for m in marks(lost, "error_bars")] == ["Drug"]
    assert "Not estimable: 95% CI at 224 days for Placebo." in lost.notes


@pytest.mark.parametrize("wrong", ["ticks", True, [], [-3], [10, "x"]])
def test_times_of_intervals(wrong):
    with pytest.raises(InputError, match="times="):
        draw().error_bars(times=wrong)


# ---- axes and frame


def test_the_curve_at_100_does_not_lie_on_the_border():
    def top(plot):
        plot = plot._layout_of().plots[0]
        return plot.y.scale.high

    assert top(draw()) == 100
    assert 100 < top(draw().borders()) < 106
    assert top(draw().borders().y_axis(limits=(0, 100))) == 100


@pytest.mark.parametrize(
    ("label", "more", "title"),
    [
        ("Overall survival", {"display_unit": "months"}, "Overall survival (months)"),
        (
            "Overall survival (days)",
            {"display_unit": "months"},
            "Overall survival (months)",
        ),
        ("Days since start", {"display_unit": "weeks"}, "Weeks since start"),
        ("Study day", {}, "Study day"),
        ("Survival (OS)", {"display_unit": "weeks"}, "Survival (OS), weeks"),
    ],
)
def test_the_axis_names_the_time_and_its_unit(label, more, title):
    plot = draw(time={"days": label}, time_unit="days", **more)
    assert said(plot, "axis_labels").split(" | ")[0] == title


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (lambda p: p.x_axis(ticks="every month"), "every 3"),
        (lambda p: p.x_axis(ticks=["2024-01-01"]), "is not a number"),
        (lambda p: p.x_axis(limits=("2024-01-01", None)), "It holds numbers"),
        (lambda p: p.add_refline(x="2024-06-01"), "It holds numbers"),
    ],
)
def test_words_for_dates_on_an_axis_of_numbers(change, says):
    with pytest.raises(InputError, match=says):
        change(draw())._layout_of()


def test_a_date_is_no_time_to_an_event():
    data = PEOPLE.assign(day=pd.Timestamp("2024-01-01"))
    with pytest.raises(InputError, match="date"):
        draw(data, time="day")


# ---- the legend


def test_the_title_of_the_legend_heads_the_names():
    plot = draw().legend(title="Treatment")
    assert "Treatment" in said(plot, "legend")
    panels = draw(panels="sex").legend(title="Treatment")
    assert "Treatment" in said(panels) and faults(panels._layout_of()) == []


def test_a_legend_with_results_has_one_row_for_each_group():
    with pytest.raises(InputError, match=r"add_stats\(visible=False\)"):
        draw().legend(ncols=2)._layout_of()
    draw().add_stats(visible=False).legend("bottom", ncols=2)._layout_of()


# ---- texts and notes


def test_only_what_is_printed_is_explained():
    months = pd.DataFrame({"m": range(1, 13), "died": [1, 0, 0] * 4, "g": [*"ab"] * 6})
    plot = ts.plot.survival(months, time="m", event={"died": 1}, by="g")
    assert "NE" in said(plot) and plot.notes[-1] == "Abbreviation: NE, not estimable."
    assert not any("Abbreviation" in n for n in plot.add_stats("events").notes)
    own = plot.replace_text({plot.notes[-1]: "NE = not reached."})
    assert own.notes[-1] == "NE = not reached."
    for nothing in ("", None):
        none = plot.replace_text({plot.notes[-1]: nothing})
        assert not any("Abbreviation" in n for n in none.notes)


def test_a_report_prints_the_abbreviations_below_the_footnotes_of_the_user(tmp_path):
    months = pd.DataFrame({"m": range(1, 13), "died": [1, 0, 0] * 4, "g": [*"ab"] * 6})
    plot = ts.plot.survival(months, time="m", event={"died": 1}, by="g")
    path = tmp_path / "one.rtf"
    tr.Report(plot).add_footnote("Source: registry").save(str(path))
    text = path.read_text()
    assert text.index("Source: registry") < text.index("Abbreviation:")


def test_other_names_change_no_number():
    plot = draw()
    new = plot.replace_text({"Placebo": "Control"})
    assert "Control" in said(new) and "Placebo" not in said(new)
    pd.testing.assert_frame_equal(plot.numbers, new.numbers)


def test_six_panels_can_be_read():
    data = PEOPLE.assign(part=[f"P{i // 20}" for i in range(120)])
    plot = draw(data, panels="part")
    page = plot._layout_of()
    assert faults(page) == [] and len(page.plots) == 6


def looks_of(plot):
    looks = plot._looks()
    return {
        m.group: (k["color"], str(k["linestyle"]))
        for m in marks(plot, "lines")
        if (k := looks.look("lines", m.group, own=m.own))
    }


def test_a_group_keeps_its_look_when_another_is_left_out():
    both = looks_of(draw())
    alone = looks_of(draw(where={"arm": "Drug"}))
    assert alone == {"Drug": both["Drug"]}


def test_twenty_groups_have_twenty_looks():
    data = PEOPLE.assign(arm=[f"Arm {i % 20 + 1:02d}" for i in range(120)])
    assert len({*looks_of(draw(data, levels=None)).values()}) == 20


def test_an_empty_label_leaves_the_name_of_the_axis_out():
    assert "days" not in said(draw().x_axis(label=""), "axis_labels")
