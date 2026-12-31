"""What people call the parts of a figure, what each is for, and its name elsewhere."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Noun:
    """One part or area of a figure."""

    name: str
    says: str
    sas: str = ""
    ggplot2: str = ""
    matplotlib: str = ""


NOUNS: Mapping[str, Noun] = {
    # around the data
    "title": Noun(
        "Title", "What the figure shows, in one line above it. In a report, the report "
        "has the title.", "TITLE, ENTRYTITLE", "labs(title = )", "suptitle"),
    "panel_headings": Noun(
        "Panel heading", "Which part of the data a panel shows. SAS says cell header, "
        "ggplot2 says strip.", "CELLHEADER", "strip.text", "set_title"),
    "legend": Noun(
        "Legend", "Which color, line or symbol belongs to which group.",
        "KEYLEGEND, DISCRETELEGEND", "legend.position", "legend"),
    "x_axis": Noun(
        "X axis", "The scale from left to right: its label, its ticks and its range.",
        "XAXIS, XAXISOPTS=", "scale_x_continuous()", "set_xlim, set_xticks"),
    "y_axis": Noun(
        "Y axis", "The scale from bottom to top: its label, its ticks and its range.",
        "YAXIS, YAXISOPTS=", "scale_y_continuous()", "set_ylim, set_yticks"),
    "x2_axis": Noun(
        "Second x axis", "The x axis once more at the top, as it is or in another "
        "unit.",
        "X2AXIS, X2AXISOPTS=", "sec_axis()", "secondary_xaxis"),
    "y2_axis": Noun(
        "Second y axis", "The y axis once more at the right, as it is or in another "
        "unit.", "Y2AXIS, Y2AXISOPTS=", "sec_axis()", "secondary_yaxis"),
    "axis_labels": Noun(
        "Axis label", "What an axis measures, with the unit.", "LABELATTRS=",
        "axis.title", "set_xlabel, set_ylabel"),
    "tick_labels": Noun(
        "Tick labels", "The numbers, dates or names at the ticks. SAS: tick values.",
        "VALUEATTRS=, TICKVALUEATTRS=", "axis.text", "tick_params"),
    "axis_lines": Noun(
        "Axis line and ticks", "The line of an axis, and the short strokes that mark "
        "its numbers.", "GraphAxisLines", "axis.line, axis.ticks", "spines"),
    "grid": Noun(
        "Grid lines", "Light lines behind the data at each tick. The eye follows them "
        "from a value to the axis.", "GRID, GRIDDISPLAY=", "panel.grid.major", "grid"),
    "minor_grid": Noun(
        "Minor grid lines", "Finer lines between the grid lines. They help most on a "
        "log axis.", "MINORGRID", "panel.grid.minor", 'grid(which="minor")'),
    "border": Noun(
        "Border", "A line around the plot area. SAS draws it by default.",
        "WALLDISPLAY=, NOBORDER", "panel.border", "spines"),
    "stripes": Noun(
        "Stripes", "A light ground behind every second row, so that the eye stays in "
        "its row.", "COLORBANDS=", "geom_rect()", "axhspan"),
    "footnote": Noun(
        "Footnote", "Methods, abbreviations and remarks, in small letters below "
        "everything.", "FOOTNOTE, ENTRYFOOTNOTE", "labs(caption = )", "Figure.text"),
    # the data
    "group": Noun(
        "Group", "One value of the column in by=, for example one treatment. It has "
        "the same color in every part.", "GROUP=, STYLEATTRS", "scale_color_manual()",
        "color="),
    "lines": Noun(
        "Line or curve", "Connects the values of one group. A survival curve goes down "
        "in steps.", "SERIES, STEP", "geom_line(), geom_step()", "plot, step"),
    "fit_lines": Noun(
        "Fit line", "The line or curve that was calculated from the points of one "
        "group, such as a regression line.", "REG, LOESS", "geom_smooth()",
        "polyfit, plot"),
    "points": Noun(
        "Markers", "One symbol for each value or estimate.", "SCATTER", "geom_point()",
        "scatter"),
    "bars": Noun(
        "Bars", "The length shows the value. In a timeline a bar goes from start to "
        "end.", "VBAR, HIGHLOW", "geom_col()", "bar"),
    "inner_bars": Noun(
        "Inner bars", "Thinner bars that lie on the bars, such as the time in response "
        "within the time on treatment.", "HIGHLOW, BARWIDTH=", "geom_segment()",
        "barh(height=)"),
    "bands": Noun(
        "Confidence band", "The confidence interval along a curve, as an area.", "BAND",
        "geom_ribbon()", "fill_between"),
    "boxes": Noun(
        "Box", "The middle half of the values, from the first to the third quartile.",
        "VBOX, BOXPLOT", "geom_boxplot()", "boxplot"),
    "whiskers": Noun(
        "Whiskers", "From the box to the last value that is not an outlier.",
        "WHISKERATTRS=", "geom_boxplot()", "boxplot(whiskerprops=)"),
    "medians": Noun(
        "Median", "Half of the values lie below it. In a survival figure, dotted lines "
        "go from the curve to the median time.", "MEDIANATTRS=, DROPLINE",
        "geom_boxplot()", "boxplot(medianprops=)"),
    "means": Noun(
        "Mean", "The average, as a symbol in the box.", "MEANATTRS=", "stat_summary()",
        "boxplot(showmeans=)"),
    "outliers": Noun(
        "Outliers", "Single values beyond the whiskers.", "OUTLIERATTRS=",
        "geom_boxplot()", "boxplot(flierprops=)"),
    "intervals": Noun(
        "Error bars", "The confidence interval of each estimate, as a line.",
        "YERRORLOWER=, YERRORUPPER=", "geom_errorbar()", "errorbar"),
    "censored": Noun(
        "Censoring marks", "Subjects without the event up to their last visit.",
        "SCATTER", "geom_point()", "scatter"),
    "marks": Noun(
        "Event marks", "Single events, such as a dose or a death.", "SCATTER",
        "geom_point()", "scatter"),
    "arrows": Noun(
        "Arrows", "The way from one box to the next, or something that still goes on.",
        "VECTOR", "geom_segment()", "annotate"),
    "reflines": Noun(
        "Reference line", "A line at a value that matters, such as no difference or "
        "the day of the analysis.", "REFLINE, REFERENCELINE",
        "geom_vline(), geom_hline()", "axvline, axhline"),
    "shading": Noun(
        "Shaded range", "A period or a normal range, behind the data.", "BLOCKPLOT",
        "geom_rect()", "axvspan, axhspan"),
    "brackets": Noun(
        "Bracket", "Connects two groups that were compared.", "DRAWLINE",
        "geom_segment()", "plot"),
    "axis_table": Noun(
        "Axis table", "Numbers below the axis, each under its place on it: the "
        "number at risk, the events, the number of patients. R users say risk table.",
        "XAXISTABLE, AXISTABLE",
        "geom_text()", "text"),
    "text_columns": Noun(
        "Text columns", "Names, counts and estimates in the rows of the plot. SAS says "
        "axis table.", "YAXISTABLE, AXISTABLE", "geom_text()", "text"),
    "data_labels": Noun(
        "Data labels", "A text at a value.", "DATALABEL=", "geom_text()", "annotate"),
    "stats": Noun(
        "Statistics", "What the figure calculates and prints: median, hazard ratio, "
        "p-value. In a corner of the plot, SAS says inset.", "INSET", "annotate()",
        "text"),
    # areas
    "graph_area": Noun(
        "Graph area", "Everything: the whole picture with its title and notes. Its "
        "size is the size of the file.", "GRAPHPERCENT", "plot.background", "Figure"),
    "layout_area": Noun(
        "Layout area", "The graph area without title and footnotes: the plots with "
        "their axes, legend and numbers.", "LAYOUTPERCENT"),
    "cell": Noun(
        "Panel", "One plot with its heading and axes, in a figure that has several. "
        "SAS says cell, ggplot2 says facet.", "PANELBY", "facet_wrap()", "subplots"),
    "plot_area": Noun(
        "Plot area", "The rectangle between the axes. SAS says wall, ggplot2 says "
        "panel, matplotlib says axes.", "WALLPERCENT, GraphWalls", "panel.background",
        "Axes"),
    "data_area": Noun(
        "Data area", "The part of the plot area that the data reach, from the lowest "
        "to the highest value. ``limits=`` of an axis shows less or more of it.",
        "DATAVALUE", "", "transData"),
    "gutter": Noun(
        "Gutter", "The space between two panels.", "COLUMNGUTTER=, ROWGUTTER=",
        "panel.spacing", "subplots_adjust(wspace=)"),
}  # fmt: skip
SAYS: Mapping[str, Mapping[str, str]] = {
    "concentration": {
        "lines": "Connects the means of one group.",
        "points": "The mean of a group at one time. On a log axis, a mean of 0 is an "
        "arrow at the edge.",
        "intervals": "The standard deviation, or what stats= asks for, as a line.",
        "reflines": "The limit of quantification, on a log axis.",
    },
    "cumulative_incidence": {
        "lines": "The percent of subjects with the event over time, for each group.",
        "censored": "A mark where a subject was last seen without an event.",
        "stats": "The events, the competing events and the p-value of Gray's test.",
    },
    "hazard": {
        "lines": "The hazard of each group. It has one height in each interval.",
        "intervals": "The confidence interval of each hazard, as a line.",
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
        "intervals": "The confidence interval of each difference or ratio, as a line.",
        "text_columns": "The names of the events, the differences or ratios, and if "
        "you ask for them the counts of each group.",
        "reflines": "The line of no difference: 0, or 1 for a ratio.",
        "data_labels": "The percent beside each dot.",
    },
    "swimmer": {
        "bars": "The lane of a subject. The longest stands at the top.",
        "marks": "An event of a subject, such as a response or a death.",
        "arrows": "Something that still goes on, from ongoing=, or a bar that goes on "
        "beyond the axis.",
        "data_labels": 'The texts of the column in "text", beside their symbols.',
        "text_columns": "The id of each subject, and what you name in columns=.",
        "panel_headings": "The group of the subjects, from panels=.",
    },
    "flow": {
        "boxes": "The frame around the subjects of one stage, for each group.",
        "arrows": "The way from one box to the next.",
        "data_labels": "The words and the numbers in the boxes.",
        "panel_headings": "The names of the stages at the left edge, such as "
        "Enrollment and Allocation.",
        "stripes": "The gray strip behind the name of a stage.",
    },
    "ecdf": {
        "lines": "One curve for each group: the percent of subjects at or below each "
        "value.",
        "stats": "The number of subjects, and how many reach a value of at=.",
        "reflines": "A value that matters, from at=.",
    },
    "histogram": {
        "bars": "The height shows how many values lie between the two ends of the bar.",
        "lines": "A normal curve or a smooth density, with curve=.",
        "panel_headings": "The name of the group, and how many values it has.",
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
        "stats": "The subjects of each group, and those in the upper right corner.",
    },
    "shift": {
        "points": "A subject. Above the thin line, the later value is higher. A larger "
        "symbol means several subjects at the same place.",
        "reflines": "No change, the same change with changes=, and a limit that is the "
        "same for all subjects.",
        "shading": "The range of the limits, if they differ between subjects.",
        "stats": "The subjects of each group, and those who became high or low.",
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
        "data_labels": 'The texts of the column in "text", beside their points.',
        "panel_headings": "The names that you wrote in panels=.",
    },
}
"""What a part is in one figure, if the general sentence does not fit it."""
AREAS = ("graph_area", "layout_area", "cell", "plot_area", "data_area", "gutter")


def says_of(figure: str, part: str) -> str:
    """One sentence on a part, as this figure uses it."""
    return SAYS.get(figure, {}).get(part, NOUNS[part].says)
