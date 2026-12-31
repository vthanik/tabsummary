# Words of the figures that are not rebuilt yet

<!-- Goes away with the last old figure. -->

## Shared parameters

{{figure_words}}

## Parameters

`id`
:   Column that identifies the subject: `id="USUBJID"`. Required if a subject has several rows, if
    you use `out_of`, or if the figure draws a line for each subject. Not needed after
    [`ts.subject_data`](../subject_data.md).

`by`
:   Column that defines the groups, for example the treatment. Each group has its own color, and in
    many figures its own line type and symbol. Default: one group with all subjects, or the groups
    of `ts.subject_data`.

    - One column, for example `by="TRT01A"`, the treatment.
    - A list of columns, for example `by=["TRT01A", "SEX"]`. Each combination, such as `Placebo, F`, is
      a group.

    A subject without a group is excluded, and a note counts them. The order of the groups also sets
    their colors. It comes from `levels`, or else from the [data](../../guide/order.md).

`out_of`
:   Data frame with all subjects, one row each: `out_of=adsl`. Use it if `data` does not contain the
    groups, or lacks the subjects without an event. The two are joined on the `id` column. Not
    needed after `ts.subject_data`.

`where`
:   Selects rows of the data. Default: all rows.

    - The column has one value, for example `{"PARAMCD": "SYSBP"}` for the systolic blood pressure.
    - The column has one of several values, for example `{"AVISIT": ["Week 8", "Week 16"]}` for two
      visits.
    - A comparison with `>`, `>=`, `<` or `<=`, for example `{"AGE": ">=65, <75"}`. A comma means
      "and". Dates and times work too: `{"RANDDT": ">=2013-06-01"}`, `{"CLOCK": ">=2024-03-04 08:30"}`.
      [More on them](../../guide/order.md#select-dates-and-times).
    - Any other value, for example `{"RACE": "!=White"}`.
    - The cell is empty, for example `{"DTHMONTH": None}` for subjects without a month of death, or not
      empty, `{"DTHMONTH": "!="}`.

    If you name several columns, all conditions must be true. If no rows are left, an error says so.
    After `ts.subject_data`, a column of the subjects, such as the sex, belongs in the `where` of
    `ts.subject_data`.

`levels`
:   Order and names of the values of a column: groups, visits, the values of `panels` and those in
    `marks`.

    - A list sets the order, for example `{"TRT01A": ["Placebo", "Low Dose", "High Dose"]}`.
    - A dictionary also renames, for example `{"SEX": {"Women": "F", "Men": "M"}}`. The new name comes
      first, then the value in the data.
    - A list inside this dictionary combines values, for example `{"TRT01A": {"Placebo": "Placebo",
      "Any dose": ["Low Dose", "High Dose"]}}`.

    A value that you do not list is excluded, so you can also use `levels` to select groups.
    A note counts it, except for visits. `colors`, `line_types` and `symbols` refer to the new names.

`pool`
:   Adds a group that combines others: `pool={"Any dose": ["Low Dose", "High Dose"]}`. The original
    groups stay in the figure. To replace them, use `levels`. Not in figures that draw each subject
    once, such as `spider`, `swimmer` and `lines`.

`total`
:   Adds a group with all subjects. `True` labels it `Total`; a string is your own label:
    `total="All patients"`. Not in figures that draw each subject once.

`labels`
:   Labels for your columns on axes, in the legend and in headings: `labels={"AVAL": "Systolic blood
    pressure (mmHg)"}`. One dictionary can serve all figures. An empty text, `{"AGE": ""}`,
    leaves the name out. Not needed if the data frame has its labels, as a SAS data set does. To label a single axis, use `"label"` in `x_axis` or `y_axis`.

`colors`
:   Color of each group, or of each part of a bar: `colors={"Placebo": "#8A8F98", "High Dose":
    "firebrick"}`. The key is the name in the legend. The value is a hexadecimal code or any color
    name of matplotlib. Groups that you do not name keep their color. The default colors can be
    distinguished by color-blind readers and in grayscale.

`line_types`
:   Line type of each group: `"solid"`, `"dashed"`, `"dotted"`, `"dash-dot"` or `"long dash"`.
    Default: a different one for each group.

    - One line type for all groups, for example `"solid"`.
    - A dictionary with the names of your groups, for example `{"Placebo": "solid", "High Dose":
      "dotted"}`. Groups that you do not name keep their line type.

`symbols`
:   Marker of each group: `"circle"`, `"square"`, `"triangle"`, `"down"` (a triangle that points
    down), `"diamond"`, `"star"`, `"plus"`, `"cross"` or `"line"` (a short vertical line). The first
    six also exist with `open`: `"open circle"` draws only the edge. Default: a different one for each
    group. On survival curves, the symbols mark censored subjects.

    - One symbol for all groups, for example `"circle"`.
    - A dictionary with the names of your groups, for example `{"Placebo": "circle", "High Dose":
      "square"}`.

`x_axis`
:   Settings of the horizontal axis, as a dictionary with any of these keys. A single word is short
    for the scale: `x_axis="log"`, and for visits `x_axis="steps"`.

    - `"label"`: axis label.
    - `"ticks"`: positions of the ticks. The numbers are in the unit of the axis, so `"every 6"` is
      every 6 months if the times are months. Write an interval, `"every 6"`; a sequence, `"0 to 24
      by 6"`, with additional positions after a comma, `"0 to 12 by 3, 24"`; a list, `[0, 6, 12]`;
      or a dictionary with your own tick labels, `{"Start": 0, "One year": 12}`. For dates:
      `"every month"`, `"every 3 months"`, `"every 2 weeks"`, `"every 10 days"`, `"every year"`, or a
      list of dates.
    - `"min"` and `"max"`: axis limits. Values outside are not drawn, and in many figures a note
      counts them. For dates, a text such as `"2024-01-31"`, or a date object.
    - `"format"`: only for dates, how a label is written, in the codes of Python: `"%d %b %Y"` prints
      31 Jan 2024. Default: the month or day, with the year below it where it changes.
    - `"scale"`: `"linear"` (default) or `"log"`. A log axis cannot show 0 or negative values. For the
      visits in `means` and `lines` also `"steps"`, which puts all visits at the same
      distance from each other. [Example](lines.md).
    - `"base"`: base of a log axis, a number above 1. With `2`, the ticks are at 1, 2, 4 and 8.
      Default: 10. Requires `"scale": "log"`.
    - `"show"`: number format of the ticks: `"number"` (default), `"percent"`, and for a log axis
      `"power"` or `"exponent"`.
    - `"reverse"`: `True` reverses the axis.
    - `"grid"`: `True` draws a grid line at each tick, `False` removes them. The default depends on the
      figure: a shift plot has them, a mean plot has only horizontal ones.
    - `"minor_ticks"`: short tick marks, without labels, between the others. `True` places them for
      you. Or write them like `"ticks"`: an interval, `"every 1"`, or a list, `[3, 9]`. Default:
      `False`.
    - `"minor_grid"`: `True` draws a fine grid line at each minor tick. It adds the minor ticks and the
      grid, so you need no other key. Default: `False`.

`y_axis`
:   Settings of the vertical axis, with the same keys as `x_axis`: `{"label": "Change (mmHg)",
    "min": -20, "max": 10}`.

`x2_axis`
:   Second horizontal axis, at the top of the plot. It shows the same data, repeated or in another unit.

    - `True`: the same ticks and labels as the axis at the bottom.
    - A dictionary with any of these keys:
        - `"label"`: axis label, for example `"Years"`. Required with another unit.
        - `"multiply"`: a number above 0. The value on the second axis is the value on the first axis
          multiplied by it, for example `1 / 12` for months to years. Default: 1.
        - `"add"`: a number that is added after that, for example `32` for Celsius to Fahrenheit, with
          `"multiply": 1.8`. Default: 0.
        - `"ticks"`: written as in `x_axis`, in the unit of the second axis.

    An axis of dates and one with `"scale": "steps"` can be repeated, but not changed to another unit.

`y2_axis`
:   Second vertical axis, at the right of the plot, written as in `x2_axis`: `{"label": "Glucose
    (mmol/L)", "multiply": 0.0555}`.

`border`
:   `True` draws a line around the plot. Default: `False`, only the lines at the left and at the bottom.

`x_lines`
:   Vertical reference lines.

    - A dictionary with the position and the label, for example `{24: "End of treatment"}`. On an axis
      of dates, the position is a date, for example `{"2024-06-01": "Protocol amendment"}`.
    - A list of positions, without labels, for example `[8, 16]`.
    - A single position, for example `24`.

    The axis is extended to include the lines. A line beyond a `"min"` or `"max"` that you set
    raises an error.

`y_lines`
:   Horizontal reference lines, written as in `x_lines`: `{0: "No change"}`.

`panels`
:   One column that splits the figure into panels, one for each value: `panels="SEX"`. Their order and
    names come from `levels`. The panels share the time axis, and also the value axis if their values
    are similar. In figures of values over time, such as `means`, each panel has its own value axis if
    the ranges differ strongly, as for several laboratory tests, and a note says so.

`panel_columns`
:   Number of panels in a row: `panel_columns=2`. The default is up to three, or two in figures with
    wide panels. Not in `ts.plot.heatmap`, which draws all panels in one row.

`marks`
:   Symbols for events, in figures with a lane, a bar or a line for each subject. The key is the
    name in the legend, the value a dictionary: `{"Death": {"day": "DTHMONTH", "symbol":
    "square"}}`, where `DTHMONTH` is the column with the month of death. In `swimmer` and `spider`, the
    legend also shows the number of subjects with the event. A subject with several events counts once.
    All keys of the inner dictionary are optional:

    - `"day"`: column with the time of the event, in the same unit as the times in your data. With
      `show_in`, it is converted like them. An empty cell means no event. A time after the end of the
      lane is drawn at its place. Without `"day"`, the symbol is placed at the end of the lane or line,
      and in `timeline` at the last day that the bars of the subject contain. If the bars are drawn from
      dates, this column must contain dates too.
    - `"data"`: data frame with the events. Default: the one with the subjects.
    - `"where"`: condition that selects the events, written as in `where`.
    - `"keep"`: `"first"` or `"last"` draws only one event for each subject. Default: all.
    - `"split"`: column whose values get a symbol and a legend entry each.
    - `"symbol"`: one of the names in `symbols`, or `"arrow"` for something that is ongoing.
    - `"color"`: a color, as in `colors`.
    - `"fill"`: `False` draws an open symbol.
    - `"text"`: column with a text to print beside each symbol, such as the number of the subject.
    - `"id"`: the subject column of `"data"`, if it has another name there.

    Symbols and colors that you do not set are chosen so that all marks differ.

`numbers_below`
:   Rows of numbers below the axis, one row for each group.

    - One name or a list, for example `["n", "mean (sd)"]`. The names and the default differ between
      the figures.
    - A dictionary sets the headings, for example `{"at risk": "Still in the trial"}`. The key is the
      name of the numbers, the value your text. Not in `spider`.
    - `False` removes the rows.

`legend`
:   Position of the legend, as a word or a dictionary. `False` removes it. The legend covers no data,
    unless you place it in the plot.

    - A word is the side: `"bottom"` (default), `"top"`, `"left"` or `"right"`. A second word aligns
      the legend on that side: `"top right"` is above the plot, at its right end, and `"right center"`
      beside the plot, at the middle of its height.
    - A dictionary has any of these keys: `"position"`, the words above; `"columns"`, how many entries
      stand side by side, or `"rows"`, how many rows there are; `"border"`, `True` for a frame; and
      `"inside"`, `True` for a legend in the plot. For example `{"position": "right", "columns": 2}`.
    - `"title"` is the text in bold before the groups, for example `{"title": "Treatment"}`. `""` removes it.
    - In the plot, `"position"` can also be two numbers from 0 to 1, for example `(0.02, 0.6)`.

    A figure whose groups are named at the axis, such as a box plot without `time`, has no legend.

`texts`
:   Replaces any text of the figure: names of groups, tick labels, headings and notes. The key is the
    text as printed, the value the new text: `texts={"Placebo": "Control"}`. An empty string removes a
    note. A key that is not in the figure raises an error.

`size`
:   Width and height in inches, two numbers up to 60: `size=(7.2, 3.9)`. One inch is 2.54 cm. Default:
    7.2 wide, which fits the page of a report, and as high as the content needs, 3.9 for a single plot.
    The font size does not change, so a larger figure has more room. The notes are added below, so the
    file is a little higher.

`decimal_mark`
:   Decimal separator of all printed numbers: `","` shows 1,5 instead of 1.5.

`per_page`
:   Maximum number of rows or subjects on a page, a whole number from 1: `per_page=10`. The others
    continue on the next page with the same axes. Default: as few pages as possible with at most 20
    rows each, and about the same number on every page. In `waterfall`, all subjects are on one page.
    Only in `swimmer`, `waterfall`, `dots`, `butterfly` and `heatmap`.

## See also

[Change a figure](../figure.md), for the figures that are rebuilt.
