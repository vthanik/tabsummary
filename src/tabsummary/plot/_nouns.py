"""What people call the parts of a figure, and what each is for."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Noun:
    """One part or area of a figure."""

    name: str
    says: str


NOUNS: Mapping[str, Noun] = {
    # around the data
    "title": Noun(
        "Title",
        "What the figure shows, in one line above it. In a report, the report has "
        "the title.",
    ),
    "panel_labels": Noun("Panel label", "Which part of the data a panel shows."),
    "legend": Noun("Legend", "Which color, line or symbol belongs to which group."),
    "x_axis": Noun(
        "X axis",
        "The scale from left to right: its label, its ticks and its range.",
    ),
    "y_axis": Noun(
        "Y axis",
        "The scale from bottom to top: its label, its ticks and its range.",
    ),
    "x2_axis": Noun(
        "Second x axis",
        "The x axis once more at the top, as it is or in another unit.",
    ),
    "y2_axis": Noun(
        "Second y axis",
        "The y axis once more at the right, as it is or in another unit.",
    ),
    "axis_labels": Noun("Axis label", "What an axis measures, with the unit."),
    "tick_labels": Noun("Tick labels", "The numbers, dates or names at the ticks."),
    "axis_lines": Noun(
        "Axis line and ticks",
        "The line of an axis, and the short strokes that mark its numbers.",
    ),
    "grid": Noun(
        "Grid lines",
        "Light lines behind the data at each tick. The eye follows them from a "
        "value to the axis.",
    ),
    "minor_grid": Noun(
        "Minor grid lines",
        "Finer lines between the grid lines. They help most on a log axis.",
    ),
    "borders": Noun("Border", "A line around the plot area."),
    "stripes": Noun(
        "Stripes",
        "A light ground behind every second row, so that the eye stays in its row.",
    ),
    "colorbar": Noun(
        "Color bar",
        "Which color belongs to which number, as a strip with ticks.",
    ),
    "add_footnote": Noun(
        "Footnote",
        "Methods, abbreviations and remarks, in small letters below everything.",
    ),
    # the data
    "group": Noun(
        "Group",
        "One value of the variable in by=, for example one treatment. It has the same"
        " color in every part.",
    ),
    "lines": Noun(
        "Line or curve",
        "Connects the values of one group. A survival curve goes down in steps.",
    ),
    "fit_lines": Noun(
        "Fit line",
        "The line or curve that was calculated from the points of one group, such "
        "as a regression line.",
    ),
    "points": Noun("Markers", "One symbol for each value or estimate."),
    "bars": Noun(
        "Bars",
        "The length shows the value. In a timeline a bar goes from start to end.",
    ),
    "inner_bars": Noun(
        "Inner bars",
        "Thinner bars that lie on the bars, such as the time in response within the"
        " time on treatment.",
    ),
    "cells": Noun(
        "Cells",
        "One rectangle for each row and column. Its color shows the value.",
    ),
    "areas": Noun(
        "Areas",
        "A region with a color, such as stacked percentages or a circle.",
    ),
    "bands": Noun(
        "Band",
        "The confidence interval along a curve, as an area.",
    ),
    "boxes": Noun(
        "Box",
        "The middle half of the values, from the first to the third quartile.",
    ),
    "whiskers": Noun(
        "Whiskers",
        "From the box to the last value that is not an outlier.",
    ),
    "medians": Noun(
        "Median",
        "Half of the values lie below it. In a survival figure, dotted lines go "
        "from the curve to the median time.",
    ),
    "means": Noun("Mean", "The average, as a symbol in the box."),
    "outliers": Noun("Outliers", "Single values beyond the whiskers."),
    "error_bars": Noun(
        "Error bars",
        "The confidence interval of each estimate, as a line.",
    ),
    "censored": Noun(
        "Censoring marks",
        "Subjects without the event up to their last visit.",
    ),
    "marks": Noun("Event marks", "Single events, such as a dose or a death."),
    "arrows": Noun(
        "Arrows",
        "The way from one box to the next, or something that still goes on.",
    ),
    "reflines": Noun(
        "Reference line",
        "A line at a value that matters, such as no difference or the day of the "
        "analysis.",
    ),
    "shading": Noun("Shaded range", "A period or a normal range, behind the data."),
    "brackets": Noun("Bracket", "Connects two groups that were compared."),
    "axis_table": Noun(
        "Axis table",
        "Numbers below the axis, each under its place on it: the number at risk, "
        "the events, the number of patients. In a horizontal figure at the right.",
    ),
    "text_columns": Noun(
        "Text columns",
        "Names, counts and estimates in the rows of the plot.",
    ),
    "data_labels": Noun("Data labels", "A text at a value."),
    "add_stats": Noun(
        "Statistics",
        "What the figure calculates and prints: median, hazard ratio, p-value.",
    ),
    # areas
    "graph_area": Noun(
        "Graph area",
        "Everything: the whole picture with its title and notes. Its size is the "
        "size of the file.",
    ),
    "layout_area": Noun(
        "Layout area",
        "The graph area without title and footnotes: the plots with their axes, "
        "legend and numbers.",
    ),
    "cell": Noun(
        "Panel",
        "One plot with its label and axes, in a figure that has several.",
    ),
    "plot_area": Noun("Plot area", "The rectangle between the axes."),
    "data_area": Noun(
        "Data area",
        "The part of the plot area that the data reach, from the lowest to the "
        "highest value. ``limits=`` of an axis shows less or more of it.",
    ),
    "gutter": Noun("Gutter", "The space between two panels."),
}
SAYS: Mapping[str, Mapping[str, str]] = {
    "concentration": {
        "lines": "Connects the means of one group.",
        "points": "The mean of a group at one time. On a log axis, a mean of 0 is an "
        "arrow at the edge.",
        "bands": "The standard deviation, or what stats= asks for, as an area.",
        "error_bars": "The standard deviation, or what stats= asks for, as a line.",
        "reflines": "The limit of quantification, on a log axis.",
    },
    "cumulative_incidence": {
        "lines": "The percent of subjects with the event over time, for each group.",
        "censored": "A mark where a subject was last seen without an event.",
        "add_stats": "The events, the competing events and the p-value of Gray's test.",
    },
    "hazard": {
        "lines": "The hazard of each group. It has one height in each interval.",
        "bands": "The confidence interval of each hazard, as an area.",
        "error_bars": "The confidence interval of each hazard, as a line.",
    },
    "radar": {
        "lines": "The percents of one group, from spoke to spoke.",
        "points": "The percent of a group on one spoke.",
        "bands": "The area within the line of a group.",
        "grid": "The rings are the marks of the y axis, and each spoke is a value.",
    },
    "bars": {
        "bars": "The length shows the percent or the number of subjects. In a stacked "
        "bar, each part is one value.",
        "data_labels": "The number at the end of each bar, and in each part that is "
        "large enough.",
    },
    "dots": {
        "points": "In the left plot, the percent of subjects in each group. In the "
        "right plot, how much a group differs.",
        "error_bars": "The confidence interval of each difference or ratio, as a line.",
        "text_columns": "The names of the events, the differences or ratios, and if "
        "you ask for them the counts of each group.",
        "reflines": "The line of no difference: 0, or 1 for a ratio.",
        "data_labels": "The percent beside each dot.",
    },
    "volcano": {
        "points": "An event. The farther right, the more frequent it is than in the "
        "reference group, and the higher, the smaller its p-value.",
        "reflines": "No difference, as an upright line, and the p-value of p_line=.",
        "data_labels": "The name of an event, from label_points=.",
    },
    "butterfly": {
        "bars": "The length shows the percent or the number of subjects. In a stacked "
        "bar, each part is one severity.",
        "data_labels": "The percent or the number at the end of each bar.",
        "text_columns": "The names of the events, between the two sides.",
        "panel_labels": "The group of this side, and its number of subjects.",
    },
    "states": {
        "areas": "The height is the percent of subjects in one state at this time.",
        "axis_table": "Number of subjects followed at each time. They are the 100%.",
        "panel_labels": "The group, and its number of subjects.",
    },
    "timeline": {
        "bars": "One period, from its first to its last day.",
        "marks": "Events of a single day, each kind in its own row.",
        "arrows": "The bar goes on: no end is recorded, or it started before the axis "
        "begins.",
        "text_columns": "What each row shows, under the label of its section.",
        "panel_labels": "The subject and its group.",
    },
    "swimmer": {
        "bars": "The lane of a subject. The longest stands at the top.",
        "marks": "An event of a subject, such as a response or a death.",
        "arrows": "Something that still goes on, from ongoing=, or a bar that goes on "
        "beyond the axis.",
        "data_labels": 'The texts of the variable in "text", beside their symbols.',
        "text_columns": "The id of each subject, and what you name in columns=.",
        "panel_labels": "The group of the subjects, from panels=.",
    },
    "flow": {
        "boxes": "The frame around the subjects of one stage, for each group.",
        "arrows": "The way from one box to the next.",
        "data_labels": "The words and the numbers in the boxes.",
        "panel_labels": "The names of the stages at the left edge, such as "
        "Enrollment and Allocation.",
        "stripes": "The gray strip behind the name of a stage.",
    },
    "sankey": {
        "group": "A category. It has the same color at every visit.",
        "bars": "A category at a visit. The height shows how many subjects it has.",
        "bands": "The subjects who go from one category to another or the same one "
        "at the next visit.",
        "data_labels": "The number of subjects of each bar and band.",
        "tick_labels": "The names of the visits.",
        "legend": "The names of the categories.",
        "panel_labels": "The name of the group, and how many subjects it has.",
    },
    "sunburst": {
        "group": "A category of the inner ring, with everything outside of it.",
        "areas": "The width of a segment shows how many rows belong to it. It lies "
        "outside of the category that it divides.",
        "lines": "From a segment of the outer ring to its name.",
        "data_labels": "The names and numbers of the segments, and the total in the "
        "center.",
        "legend": "The categories of the inner ring.",
        "panel_labels": "The name of the group. Each group has its own picture.",
    },
    "upset": {
        "bars": "Above: the subjects with exactly this combination. At the left: all "
        "subjects in the set.",
        "points": "A dark dot: these subjects are in the set. A light one: they are "
        "not.",
        "lines": "Connects the dots of a combination.",
        "data_labels": "The number of subjects at each bar.",
        "tick_labels": "The names of the sets.",
        "axis_labels": "What the bars above and at the left count.",
    },
    "venn": {
        "group": "A set, by its name.",
        "areas": "A circle is a set. Where circles overlap, subjects are in both sets.",
        "data_labels": "How many subjects are in exactly these sets, in each set (n), "
        "and in none of them.",
        "tick_labels": "The names of the sets.",
        "panel_labels": "The name of the group, and how many subjects it has.",
    },
    "ecdf": {
        "lines": "One curve for each group: the percent of subjects at or below each "
        "value.",
        "add_stats": "The number of subjects, and how many reach a value of at=.",
        "reflines": "A value that matters, from at=.",
    },
    "histogram": {
        "bars": "The height shows how many values lie between the two ends of the bar.",
        "lines": "A normal curve or a smooth density, with curve=.",
        "panel_labels": "The name of the group, and how many values it has.",
    },
    "waterfall": {
        "bars": "One for each subject. The length shows the value, sorted from the "
        "highest to the lowest.",
        "data_labels": "The value at the end of a bar. A bar that the axis cuts "
        "always has it.",
        "marks": "Something that is known about a subject, such as a death, with "
        "marks=.",
        "reflines": "The line at 0, and those that you add.",
    },
    "spider": {
        "lines": "The values of one subject. Each line starts at 0 with a change of 0.",
        "points": "One symbol for each value.",
        "marks": "An event of a subject, such as a new lesion, with marks=.",
        "data_labels": "The id of each subject in highlight=, and the texts of marks=.",
        "reflines": "The line at 0, and those that you add.",
    },
    "hys_law": {
        "points": "A subject, at its highest values. A cross means that both were "
        "high, but too far apart.",
        "reflines": "The two thresholds, limits=.",
        "data_labels": "The number of subjects in each corner, and the name of each "
        "subject in the upper right one.",
        "add_stats": "The subjects of each group, and those in the upper right corner.",
    },
    "shift": {
        "points": "A subject. Above the thin line, the later value is higher. A larger "
        "symbol means several subjects at the same position.",
        "reflines": "No change, the same change with changes=, and a limit that is the "
        "same for all subjects.",
        "shading": "The range of the limits, if they differ between subjects.",
        "add_stats": "The subjects of each group, and those who became high or low.",
    },
    "bland_altman": {
        "points": "A pair of measurements: the difference against the mean of both. A "
        "larger symbol means several pairs at the same position.",
        "lines": "The mean difference, and the limits of agreement above and below it.",
        "bands": "The confidence interval of each line.",
        "reflines": "No difference, and the lines that you add.",
        "add_stats": "The number of points. The mean difference, the limits and the SD "
        "can be added.",
    },
    "qq": {
        "points": "One value: its height is the value, its place across is what a "
        "normal distribution gives for its rank.",
        "fit_lines": "The normal distribution with the mean and SD of a group.",
        "bands": "Where single values of a normal distribution lie, with .bands().",
        "add_stats": "The number of values. The mean and the SD can be added.",
    },
    "dose_response": {
        "lines": "Connects the means or percentages of one group. With fit=, only if "
        "you call .lines().",
        "points": "The mean of a group at one dose, or the percent with a response.",
        "error_bars": "The confidence interval of each point.",
        "fit_lines": "The curve of the model in fit=.",
        "bands": "The confidence interval of the curve.",
        "reflines": "The line before the group in apart=, 0 for a change, and the "
        "lines that you add.",
        "add_stats": "The ED50 of each curve. E0, Emax and the Hill exponent can be "
        "added.",
    },
    "roc": {
        "lines": "One curve for each group or score. Each point of it is a cutoff.",
        "points": "The best cutoff of each curve, with youden=True.",
        "reflines": "The line of a score that is no better than chance.",
        "add_stats": "The number of subjects and events, the area under each curve, "
        "and the difference between two scores.",
    },
    "profile": {
        "lines": "Connects the values of a panel.",
        "points": "One symbol for each value. A triangle means above or below the "
        "normal range.",
        "bars": "A period, from its start to its end. In a panel of doses, the height "
        "shows the dose.",
        "arrows": "Where a bar has no recorded start or end, or goes on beyond the "
        "axis.",
        "marks": "An event of one day, such as a visit.",
        "shading": "The normal range, behind the values.",
        "data_labels": 'The texts of the variable in "text", beside their points.',
        "panel_labels": "The names that you wrote in panels=.",
    },
}
"""What a part is in one figure, if the general sentence does not fit it."""


def says_of(figure: str, part: str) -> str:
    """One sentence on a part, as this figure uses it."""
    return SAYS.get(figure, {}).get(part, NOUNS[part].says)


GRAY, OCHRE, BLUE, RUST = "#57564f", "#7d5f0c", "#2a5db0", "#b04a26"
GREEN, PURPLE, PINK, TEAL, INK = "#2b7552", "#6a3fa0", "#a3296b", "#0f766e", "#1f1e1b"
COLORS: Mapping[str, str] = {
    "graph_area": GRAY, "layout_area": OCHRE, "cell": BLUE, "plot_area": RUST,
    "data_area": GREEN, "gutter": PINK,
    "borders": PURPLE, "grid": RUST, "minor_grid": TEAL, "axis_lines": INK,
    "tick_labels": BLUE, "axis_labels": PINK, "x_axis": GRAY, "y_axis": GRAY,
    "x2_axis": GRAY, "y2_axis": GRAY,
    "reflines": RUST, "bands": GREEN, "censored": PINK, "lines": PURPLE,
    "data_labels": BLUE, "shading": OCHRE,
    "title": BLUE, "legend": RUST, "panel_labels": PURPLE, "axis_table": GREEN,
    "add_stats": PINK, "add_footnote": OCHRE,
    "whiskers": BLUE, "boxes": GREEN, "medians": RUST, "means": PINK,
    "outliers": PURPLE, "brackets": OCHRE, "group": GRAY,
    "stripes": OCHRE, "text_columns": BLUE, "error_bars": TEAL, "points": PURPLE,
    "bars": GREEN, "inner_bars": BLUE, "arrows": RUST, "marks": PINK,
    "fit_lines": RUST, "cells": GREEN, "colorbar": OCHRE, "areas": GREEN,
}  # fmt: skip
"""The color of each part: its line, its dot and its box. Two parts of one drawing on
the page of the layout never have the same, or nobody could tell them apart."""
