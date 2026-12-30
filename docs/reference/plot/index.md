# Figures

Every figure is a function in `ts.plot`, for example `ts.plot.survival(...)`. Its page describes
the parameters and shows examples to copy.

{{boxes}}

Every figure is also a method of the result of [`ts.subject_data`](../subject_data.md):
`patients.plot.waterfall(...)`. The parameters `id`, `by` and `out_of` are then set. [Guide to
figures](../../guide/figures.md)

## Shared parameters

Many figures share the following parameters. The page of each figure shows which ones it
accepts.

{{figure_words}}

## The `Figure` object

Every function returns a `Figure`. In a notebook, it is displayed at the end of a cell.

| | |
|---|---|
| `figure.save("figure.pdf")` | Save the figure as `.pdf`, `.png`, `.svg` or `.html` |
| `figure.numbers` | The numbers behind the figure, as a data frame |
| `figure.notes` | The footnotes: subjects left out, the methods and the abbreviations |
| `figure.alt` | A description of the figure for screen readers |
| `figure.axes`, `figure.pages` | The matplotlib axes and figures, for your own changes |
| `tr.figure(figure)` | Put the figure on a page with a title in PDF, Word or RTF, with the package `tabreport` |

`save` has two more arguments:

| Argument | Meaning |
|---|---|
| `dpi` | Dots per inch of a PNG file. Default: 300. Many journals ask for 600. PDF, SVG and HTML files do not use it |
| `notes` | `False` leaves out the notes below the figure |

A figure with several pages gives one PDF or HTML file. As PNG or SVG, it gives one file for each page:
`lanes_1.png`, `lanes_2.png`. In an HTML file, the values appear when you point at them.
[Example](#save-a-file-for-a-journal).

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
      list of dates. All ways, with examples: [numbers](#ticks-tick-marks-on-an-axis-of-numbers),
      [dates](#ticks-and-format-dates), [clock times](#ticks-and-format-hours-and-clock-times).
    - `"min"` and `"max"`: axis limits. Values outside are not drawn, and in many figures a note
      counts them. For dates, a text such as `"2024-01-31"`, or a date object.
    - `"format"`: only for dates, how a label is written, in the codes of Python: `"%d %b %Y"` prints
      31 Jan 2024. Default: the month or day, with the year below it where it changes.
    - `"scale"`: `"linear"` (default) or `"log"`. A log axis cannot show 0 or negative values. For the
      visits in `means`, `lines` and `boxplot` also `"steps"`, which puts all visits at the same
      distance from each other. [Example](means.md#x_axisscale-steps-visits-at-equal-distances).
    - `"base"`: base of a log axis, a number above 1. With `2`, the ticks are at 1, 2, 4 and 8.
      Default: 10. Requires `"scale": "log"`.
    - `"show"`: number format of the ticks: `"number"` (default), `"percent"`, and for a log axis
      `"power"` or `"exponent"`. [Table](#scale-base-and-show-a-log-axis).
    - `"reverse"`: `True` reverses the axis.

`y_axis`
:   Settings of the vertical axis, with the same keys as `x_axis`: `{"label": "Change (mmHg)",
    "min": -20, "max": 10}`.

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
    wide panels. Not in `ts.plot.heatmap` and `ts.plot.forest`, which draw all panels in one row.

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
    unless you place it in the plot. [Examples](#legend-the-position-of-the-legend).

    - A word is the side: `"bottom"` (default), `"top"`, `"left"` or `"right"`. A second word aligns
      the legend on that side: `"top right"` is above the plot, at its right end, and `"right center"`
      beside the plot, at the middle of its height.
    - A dictionary has any of these keys: `"position"`, the words above; `"columns"`, how many entries
      stand side by side, or `"rows"`, how many rows there are; `"border"`, `True` for a frame; and
      `"inside"`, `True` for a legend in the plot. For example `{"position": "right", "columns": 2}`.
    - `"title"` is the text in bold before the groups, for example `{"title": "Treatment"}`. `""` removes it.
      [Examples](#the-title-of-the-legend).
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
    file is a little higher. [A file of exactly this size](#save-a-file-for-a-journal).

`decimal_mark`
:   Decimal separator of all printed numbers: `","` shows 1,5 instead of 1.5.

`per_page`
:   Maximum number of rows or subjects on a page, a whole number from 1: `per_page=10`. The others
    continue on the next page with the same axes. Default: as few pages as possible with at most 20
    rows each, and about the same number on every page. In `waterfall`, all subjects are on one page.
    Only in `swimmer`, `waterfall`, `dots`, `butterfly` and `heatmap`.

## Examples

The examples use several data frames. `adsl` and `advs` come from a public CDISC study, with one
row for each subject and one row for each blood pressure measurement. `chicks` contains the
weights of young chickens on four diets. The parameters work in the same way in every figure
that accepts them.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
chicks = pd.read_csv("data/chicks.csv")
```

### `id` and `by=`: subjects and groups

```python
ts.plot.means(chicks, "weight", time="day", id="chick", by="diet")
```

Two columns form one group for each combination:

```python
ts.plot.boxplot(adsl, "AGE", by=["TRT01A", "SEX"])
```

Here, the diet of five chicks is not known. They are not in the figure, and a note counts them:

```python
unknown = chicks.assign(diet=chicks["diet"].where(chicks["chick"] > 5))
ts.plot.means(unknown, "weight", time="day", id="chick", by="diet")
```

### `out_of=`: groups from another data frame

`advs` does not contain the treatment. It is taken from `adsl` for the same `USUBJID`:

```python
pressure = {"PARAMCD": "SYSBP"}
ts.plot.means(
    advs,
    "AVAL",
    time="AVISIT",
    where=pressure,
    id="USUBJID",
    by="TRT01A",
    out_of=adsl,
)
```

With `ts.subject_data`, you set this once for all figures:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AVAL": "Systolic blood pressure (mmHg)", "AVISIT": "Visit"},
)
safety.plot.means(advs, "AVAL", time="AVISIT", where=pressure)
```

### `where=`: select rows

A string or a number selects the rows with this value, and a list the rows with any of its values. Here,
`PARAMCD` is the code of the measurement and `AVISIT` the visit:

```python
some = {"PARAMCD": "SYSBP", "AVISIT": ["Baseline", "Week 24"]}
safety.plot.means(advs, "AVAL", time="AVISIT", where=some)
```

A condition for numbers, here for subjects with a high value at baseline:

```python
high = {"PARAMCD": "SYSBP", "BASE": ">=140"}
safety.plot.means(advs, "AVAL", time="AVISIT", where=high)
```

Other conditions:

| Condition | Rows that are kept |
|---|---|
| `{"AGE": ">=65, <75"}` | From 65 to below 75. A comma means "and" |
| `{"AGE": [">80", "<60"]}` | Above 80 or below 60. A list means "or" |
| `{"RACE": "!=White"}` | Any other value, also an empty cell |
| `{"SEX": ["!=F", "!=M"]}` | None of these values |
| `{"DCSREAS": None}` | The cell is empty |
| `{"DCSREAS": "!="}` | The cell is not empty |
| `{"RANDDT": ">=2013-06-01"}` | On or after this date |
| `{"CLOCK": ">=2024-03-04 08:30"}` | From this date and time |
| `{"TIME": ">=08:30, <12:00"}` | Between these times on any day |

For an equal number, write the number, `{"AGE": 65}`. Upper and lower case differ: `"f"` is not `"F"`. The
youngest and the oldest subjects together:

```python
ts.plot.boxplot(adsl, "AGE", id="USUBJID", by="TRT01A", where={"AGE": [">80", "<60"]})
```

### `levels=`: order, names and combined groups

A list sets the order. Only the groups in the list are shown:

```python
two = {"TRT01A": ["High Dose", "Placebo"]}
safety.plot.means(advs, "AVAL", time="AVISIT", where=pressure, levels=two)
```

A dictionary also sets new names. A list inside it combines groups:

```python
joined = {"TRT01A": {"Control": "Placebo", "Any dose": ["Low Dose", "High Dose"]}}
safety.plot.means(advs, "AVAL", time="AVISIT", where=pressure, levels=joined)
```

What happens to a value that you leave out:

| `levels` for | The other values |
|---|---|
| Groups, and panels of `means` | Excluded, and a note counts them |
| Visits | Excluded without a note |
| `state` in `states` | A white area, and a note |
| `color`, and panels of figures with one line, bar or symbol for each subject | An error, because each subject needs a place. To leave out subjects, use `where` in `ts.subject_data` |

### `pool=`: add a combined group

```python
safety.plot.boxplot("AGE", pool={"Any dose": ["Low Dose", "High Dose"]})
```

### `total=`: add a total group

```python
safety.plot.boxplot("AGE", total=True)
```

With your own label:

```python
safety.plot.boxplot("AGE", total="All patients")
```

### `labels=`: label the columns

```python
safety.plot.boxplot("AGE", labels={"AGE": "Age (years)"})
```

### `colors=`: choose colors

```python
safety.plot.means(
    advs,
    "AVAL",
    time="AVISIT",
    where=pressure,
    colors={"Placebo": "grey", "Low Dose": "orange", "High Dose": "#C0392B"},
)
```

### `line_types=`: all five line types

`liver` contains subjects with a liver disease in four stages. `total` adds a fifth curve:

```python
liver = pd.read_csv("data/liver.csv")
ts.plot.survival(
    liver,
    time="days",
    event={"outcome": "died"},
    by="stage",
    total="All stages",
    line_types={
        "1": "solid",
        "2": "dashed",
        "3": "dotted",
        "4": "dash-dot",
        "All stages": "long dash",
    },
    censored=False,
    medians=False,
    time_unit="days",
    show_in="years",
)
```

A string applies to all groups. Color and symbol still distinguish them:

```python
growth = {"time": "day", "id": "chick", "by": "diet"}
ts.plot.means(chicks, "weight", **growth, line_types="solid")
```

### `symbols=`: all nine symbols

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    total="All diets",
    symbols={
        "Diet 1": "circle",
        "Diet 2": "square",
        "Diet 3": "triangle",
        "Diet 4": "down",
        "All diets": "diamond",
    },
)
```

The other four symbols:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    symbols={"Diet 1": "star", "Diet 2": "plus", "Diet 3": "cross", "Diet 4": "line"},
)
```

Open and filled symbols can be told apart in a print without colors:

```python
open_and_filled = {
    "Diet 1": "circle",
    "Diet 2": "open circle",
    "Diet 3": "square",
    "Diet 4": "open square",
}
ts.plot.means(chicks, "weight", **growth, symbols=open_and_filled)
```

A string applies to all groups:

```python
ts.plot.means(chicks, "weight", **growth, symbols="circle")
```

### `x_axis=` and `y_axis=`: label and limits

Each axis has one dictionary. `"label"` is its title, `"min"` and `"max"` are its limits:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    x_axis={"label": "Age (days)", "max": 14},
    y_axis={"label": "Weight (g)", "min": 0, "max": 200},
)
```

### `"ticks"`: tick marks on an axis of numbers

Tick marks are the short lines on an axis with a number beside them. Without `"ticks"`, the figure
chooses them. The numbers that you write are in the unit of the axis. This axis shows days, so `"every 7"`
is one mark for each week:

```python
ts.plot.means(chicks, "weight", **growth, x_axis={"label": "Day", "ticks": "every 7"})
```

There are five ways to write the marks:

| You write | Read it as | Marks |
|---|---|---|
| `"every 7"` | A mark every 7, counted from 0 | 0, 7, 14, 21 |
| `"0 to 21 by 7"` | From 0 to 21, in steps of 7 | 0, 7, 14, 21 |
| `"0, 2, 7 to 21 by 7"` | 0 and 2, then from 7 to 21 in steps of 7 | 0, 2, 7, 14, 21 |
| `[0, 10, 21]` | Only these | 0, 10, 21 |
| `{"Born": 0, "2 weeks": 14}` | "Born" at 0, "2 weeks" at 14 | Born, 2 weeks |

Closer marks at the start:

```python
ts.plot.means(
    chicks, "weight", **growth, x_axis={"label": "Day", "ticks": "0, 2, 7 to 21 by 7"}
)
```

Only certain marks. A tuple, a `range`, an array or a column of a data frame works like a list:

```python
ts.plot.means(chicks, "weight", **growth, x_axis={"label": "Day", "ticks": [0, 10, 21]})
```

Your own words. The word comes first, then its position:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    x_axis={"label": "", "ticks": {"Born": 0, "1 week": 7, "2 weeks": 14, "3 weeks": 21}},
)
```

The same ways work for `y_axis`:

```python
ts.plot.means(
    chicks, "weight", **growth, y_axis={"min": 0, "max": 300, "ticks": "every 100"}
)
```

These rules apply:

| Case | What happens |
|---|---|
| `"every 7"` on an axis that starts at 3 | The marks are 7, 14 and 21, because they are counted from 0 |
| `"0 to 25 by 6"`, where 25 is not a step | The last mark is 24 |
| Decimals and negative numbers | `"every 0.5"` and `"-20 to 20 by 10"` work |
| The order of a list, and repeated numbers | The marks are sorted, and each one is drawn once |
| A mark beyond the data | The axis gets longer, so that the mark is visible |
| A mark beyond your own `"min"` or `"max"` | An error, because the two settings contradict each other |
| More than 200 marks | An error that asks for a larger step |
| Numbers below the axis, such as subjects at risk in `survival` | They stand at the same marks |
| A log axis | Use a list, such as `[50, 100, 200]`. Equal steps do not look equal there |
| `"scale": "steps"` | A number is still a day: 7 stands between the visits on day 6 and day 8 |
| Visits with names, such as Week 4 | A list of names chooses the visits that are printed: `["Baseline", "Week 24"]` |

### `"ticks"` and `"format"`: dates

A column of dates gives a calendar axis in the figures listed in
[Dates on an axis](../../guide/figures.md#dates-on-an-axis). Without settings, the ticks are chosen for
you:

```python
screening = pd.read_csv("data/adscreen.csv", parse_dates=["RANDDT"])
screening = screening[screening["RANDDT"].notna()]
ts.plot.ecdf(screening, "RANDDT", id="USUBJID")
```

To choose them, write a step of the calendar, a list or a dictionary:

| You write | Marks |
|---|---|
| `"every day"`, `"every 10 days"` | At the start of a day |
| `"every week"`, `"every 2 weeks"` | On Mondays |
| `"every month"`, `"every 3 months"` | On the first day of a month. 2, 3, 4 and 6 months are counted from January |
| `"every year"`, `"every 5 years"` | On 1 January |
| `["2013-01-01", "2013-07-01"]` | Only at these dates |
| `{"Start": "2012-07-06", "Amendment": "2013-07-01"}` | Your own words at these dates |

Write a date as `"2013-07-01"`, or use a date object of Python or pandas. `"min"`, `"max"` and `x_lines`
accept the same:

```python
ts.plot.ecdf(
    screening,
    "RANDDT",
    id="USUBJID",
    x_axis={
        "ticks": "every 4 months",
        "min": "2012-05-01",
        "max": "2014-12-31",
        "format": "%b %Y",
    },
    x_lines={"2013-07-01": "After one year"},
)
```

`"format"` sets how a date is printed, in the
[codes of Python](https://docs.python.org/3/library/datetime.html#format-codes):

| `"format"` | Prints |
|---|---|
| Without it | Jul, with 2013 below it where the year changes |
| `"%b %Y"` | Jul 2013 |
| `"%d %b %Y"` | 01 Jul 2013 |
| `"%Y-%m-%d"` | 2013-07-01 |
| `"%d %b %H:%M"` | 01 Jul 08:00 |
| `"%H:%M"` | 08:00 |

### `"ticks"` and `"format"`: hours and clock times

`twodoses` contains the concentration of a drug over two days, after a dose at 08:00 on each day. `HOUR` is
the time since the first dose, and `CLOCK` the date and time of the sample. The data are simulated.

Time since the dose is a number, so all ways for numbers apply. 48 hours with a mark every 6 hours:

```python
doses = pd.read_csv("data/twodoses.csv", parse_dates=["CLOCK"])
drug = {"id": "SUBJECT", "by": "FORM", "scale": "linear"}
ts.plot.concentration(
    doses,
    "LEVEL",
    time="HOUR",
    **drug,
    x_axis={"ticks": "every 6", "label": "Hours after the first dose"},
    x_lines={0: "Dose 1", 24: "Dose 2"},
)
```

Days instead of hours, with your own words. `\n` starts a new line:

```python
ts.plot.concentration(
    doses,
    "LEVEL",
    time="HOUR",
    **drug,
    x_axis={
        "ticks": {"Day 1\nDose": 0, "12 h": 12, "Day 2\nDose": 24, "36 h": 36, "Day 3": 48},
        "label": "",
    },
)
```

A column with clock times gives an axis with hours and dates. If the axis is shorter than 2 days, the marks
show hours. If it is longer, they show days:

```python
first = doses[doses["HOUR"] <= 12]
ts.plot.concentration(first, "LEVEL", time="CLOCK", **drug, x_axis={"label": ""})
```

For hours on a longer axis, give the times yourself. `pd.date_range` makes them, here every 6 hours from
midnight. The date is printed once for each day, below the first hour of the day:

```python
times = pd.date_range("2024-03-04", "2024-03-06 12:00", freq="6h")
ts.plot.concentration(
    doses, "LEVEL", time="CLOCK", **drug, x_axis={"ticks": times, "label": ""}
)
```

The date and the hour in one line, every 12 hours from the first dose:

```python
times = pd.date_range("2024-03-04 08:00", "2024-03-06 08:00", freq="12h")
ts.plot.concentration(
    doses,
    "LEVEL",
    time="CLOCK",
    **drug,
    x_axis={"ticks": times, "format": "%d %b %H:%M", "label": ""},
)
```

| Which time? | Use it for |
|---|---|
| Hours since the dose, a number | Means of a group. All subjects have the same 0, also if their doses were on different dates |
| Clock time | One subject, or a study in which all samples were taken at the same moment |

### `"scale"`, `"base"` and `"show"`: a log axis

Bilirubin is very high in a few subjects with a liver disease. On a linear axis, the boxes are
hard to read:

```python
bilirubin = {"by": "stage", "labels": {"bilirubin": "Bilirubin (mg/dL)"}}
ts.plot.boxplot(liver, "bilirubin", **bilirubin)
```

`"log"` is short for `{"scale": "log"}`:

```python
ts.plot.boxplot(liver, "bilirubin", **bilirubin, y_axis="log")
```

`"base": 2` places a tick mark at each doubling:

```python
ts.plot.boxplot(liver, "bilirubin", **bilirubin, y_axis={"scale": "log", "base": 2})
```

`"show": "power"` shows the tick labels as powers:

```python
powers = {"scale": "log", "base": 2, "show": "power"}
ts.plot.boxplot(liver, "bilirubin", **bilirubin, y_axis=powers)
```

`"show": "exponent"` shows only the exponent. Describe the transformation in the label:

```python
exponents = {
    "scale": "log",
    "base": 2,
    "show": "exponent",
    "label": "Bilirubin, log2 of mg/dL",
}
ts.plot.boxplot(liver, "bilirubin", **bilirubin, y_axis=exponents)
```

| `"show"` | Prints | Use it for |
|---|---|---|
| `"number"` | 100 as 100 | The default |
| `"percent"` | 0.2 as 20% | Proportions from 0 to 1. An axis that is in percent already, as in `survival`, only gets the sign: 20 is printed as 20% |
| `"power"` | 100 as 10² | Many powers of ten. Only with `"scale": "log"` |
| `"exponent"` | 100 as 2 | Values described as log10 or log2. Only with `"scale": "log"` |

### `"show": "percent"`: show proportions as percents

`share` is the change divided by the baseline value, so 0.1 means 10%:

```python
shares = advs.assign(share=advs["CHG"] / advs["BASE"])
later = {"AVISIT": ["Week 8", "Week 16", "Week 24"]}
safety.plot.means(
    shares,
    "share",
    time="AVISIT",
    where=pressure,
    levels=later,
    y_axis={"show": "percent", "label": "Change of blood pressure"},
)
```

### `"reverse"`: reverse an axis

In this memory test, more points mean a poorer memory. On the reversed axis, a falling line
shows a decline:

```python
memory = pd.read_csv("data/adqs.csv")
safety.plot.means(
    memory,
    "CHG",
    time="AVISIT",
    levels=later,
    y_axis={"reverse": True, "label": "Change in cognitive score"},
)
```

### `x_lines=` and `y_lines=`: reference lines

The keys of the dictionary are positions, the values are the labels:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    x_lines={14: "Two weeks"},
    y_lines={41: "Weight at birth"},
)
```

A list or a number draws lines without a label:

```python
ts.plot.means(chicks, "weight", **growth, x_lines=[7, 14], y_lines=100)
```

### `panels=`: one panel for each value

`levels` sets the names and the order:

```python
safety.plot.means(
    advs,
    "AVAL",
    time="AVISIT",
    where=pressure,
    panels="SEX",
    levels={"SEX": {"Women": "F", "Men": "M"}},
)
```

With `panel_columns=1`, the panels stand below each other.

One panel for each subject. `doses` has the drug concentrations of the
[clock times above](#ticks-and-format-hours-and-clock-times):

```python
eight = doses["SUBJECT"].unique()[:8]
ts.plot.lines(
    doses[doses["SUBJECT"].isin(eight)],
    "LEVEL",
    time="HOUR",
    id="SUBJECT",
    panels="SUBJECT",
    panel_columns=4,
    x_axis={"ticks": "every 24", "label": "Hours after the first dose"},
    y_axis={"label": "Concentration (ng/mL)"},
    size=(9, 5),
)
```

Panels with very different values have their own value axes. `"min"` or `"max"` in `y_axis` sets one axis
for all of them, so that you can compare the heights:

```python
safety.plot.means(
    advs, "AVAL", time="AVISIT", panels="PARAM", y_axis={"min": 60, "max": 160}
)
```

### `marks=`: events with a symbol

Each lane is a subject of a simulated cancer trial, and its length is the time on treatment.
`"day"` is the column with the time of the event. Without `"day"`, the mark is placed at the end
of the lane:

```python
cancer = pd.read_csv("data/cancer_adsl.csv")
responses = pd.read_csv("data/cancer_adrs.csv")
scans = pd.read_csv("data/cancer_adtr.csv")
patients = ts.subject_data(
    cancer,
    id="USUBJID",
    where={"STAGE": "III", "AGE": ">=65", "TRT01P": "New drug"},
    labels={"USUBJID": "Patient", "TRTDURM": "Months"},
)
patients.plot.swimmer(
    "TRTDURM",
    marks={
        "Death": {"day": "DTHMONTH", "symbol": "square", "color": "black"},
        "Treatment ongoing": {"where": {"EOTSTT": "ONGOING"}, "symbol": "arrow"},
    },
)
```

`"data"` is another data frame with events. `"split"` shows each value of a column with its own
symbol:

```python
patients.plot.swimmer(
    "TRTDURM",
    marks={"Response": {"data": responses, "day": "STARTM", "split": "AVALC"}},
)
```

`"keep"` selects the first or last event of each subject. `"fill": False` draws an open symbol.
`"id"` is required here because the other data frame has another name for the subject column:

```python
other = scans.rename(columns={"USUBJID": "patient_no"})
smaller = {
    "data": other,
    "id": "patient_no",
    "day": "MONTH",
    "where": {"PCHG": "<=-30"},
}
patients.plot.swimmer(
    "TRTDURM",
    marks={
        "First scan with 30% less": {**smaller, "keep": "first", "symbol": "triangle"},
        "Last one": {**smaller, "keep": "last", "symbol": "down", "fill": False},
    },
)
```

`"text"` prints a column beside each symbol, here the response:

```python
patients.plot.swimmer(
    "TRTDURM",
    marks={"Response": {"data": responses, "day": "STARTM", "text": "AVALC"}},
)
```

### `numbers_below=`: numbers below the axis

| Figure | Default | Possible names |
|---|---|---|
| `means`, `boxplot` | `"n"`, the subjects at each visit | The [statistics of a table](../stats.md), such as `"mean (sd)"` |
| `lines`, `concentration` | No rows | The same |
| `survival`, `cumulative_incidence`, `hazard` | `"at risk"` | `"at risk"`, `"events"`, `"censored"` |
| `states` | `"at risk"` | `"at risk"` |
| `spider` | No rows | `"n"` |
| `bars`, upright | No rows | `"n"`, `"n/N"`, `"n (%)"` |

If two neighboring numbers would overlap, one is left out, and a note names the times.

A figure of means accepts the names of statistics of a table:

```python
safety.plot.means(
    advs,
    "AVAL",
    time="AVISIT",
    where=pressure,
    numbers_below=["n", "mean (sd)"],
)
```

A curve over time has three kinds of numbers:

```python
lung = pd.read_csv("data/lung.csv")
survival = {"time": "days", "event": {"died": 1}, "by": "sex"}
ts.plot.survival(lung, **survival, numbers_below=["at risk", "events", "censored"])
```

A string shows a single one:

```python
ts.plot.survival(lung, **survival, numbers_below="events")
```

A dictionary sets the headings:

```python
ts.plot.survival(lung, **survival, numbers_below={"at risk": "Still in the trial"})
```

`False` omits the numbers:

```python
ts.plot.survival(lung, **survival, numbers_below=False)
```

### `legend=`: the position of the legend

The first word is the side of the plot. The second word aligns the legend on that side:

| Side | Left | Center | Right |
|---|---|---|---|
| Below the plot | `"bottom left"` | `"bottom"` (default) | `"bottom right"` |
| Above the plot | `"top left"` | `"top"` | `"top right"` |

| Side | Top | Middle | Bottom |
|---|---|---|---|
| Right of the plot | `"right"` | `"right center"` | `"right bottom"` |
| Left of the plot | `"left"` | `"left center"` | `"left bottom"` |

Beside the plot, at the middle of its height:

```python
ts.plot.means(chicks, "weight", **growth, legend="right center")
```

Above the plot, at its right end. A legend that is as wide as the plot has no room to move, so this one
has two columns:

```python
ts.plot.means(chicks, "weight", **growth, legend={"position": "top right", "columns": 2})
```

`False` omits the legend:

```python
ts.plot.means(chicks, "weight", **growth, legend=False)
```

### The title of the legend

A legend that names only the groups, as in `means` and `survival`, has no title. `"title"` gives it one:

```python
ts.plot.means(chicks, "weight", **growth, legend={"title": "Diet"})
```

It works together with the other keys, for example with a position:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    legend={"title": "Diet", "position": "right center"},
)
```

In a legend with numbers, the title is the heading of the first column:

```python
ts.plot.survival(lung, **survival, legend={"title": "Sex"})
```

Some legends have a title already: the name of the column that gives the colors. `"title"` changes it, and an
empty text removes it. A legend can have a second block, such as "Events" for the symbols of `marks`.
`"title"` belongs to the first block. `texts` changes the title of the second one:

```python
older = ts.subject_data(
    cancer, id="USUBJID", by="TRT01P", where={"STAGE": "III", "AGE": ">=70"}
)
older.plot.swimmer(
    "TRTDURM",
    time_unit="months",
    marks={"Death": {"day": "DTHMONTH"}},
    legend={"title": "Treatment"},
    texts={"Events": "Milestones"},
)
```

Without both titles:

```python
older.plot.swimmer(
    "TRTDURM",
    time_unit="months",
    marks={"Death": {"day": "DTHMONTH"}},
    legend={"title": ""},
    texts={"Events": ""},
)
```

If you give the column a name with `labels={"TRT01P": "Treatment"}`, the legend uses that name too.

### `legend=`: rows and columns

Without a setting, the entries stand in one row if there is room, and beside the plot below each other.
`"columns"` says how many entries stand side by side, `"rows"` how many rows there are. Write only one of
them; the other follows from the number of groups. With four groups:

| `legend=` | First row | Second row |
|---|---|---|
| `{"rows": 1}` | 1, 2, 3, 4 | |
| `{"rows": 2}` or `{"columns": 2}` | 1, 2 | 3, 4 |
| `{"columns": 3}` | 1, 2, 3 | 4 |
| `{"columns": 1}` | 1 | 2, and so on: four rows |

The rows are filled from left to right, in the order of the groups. Every row has the same number of
entries, only the last one can have fewer. To change the order, use
[`levels`](#levels-order-names-and-combined-groups).

```python
ts.plot.means(chicks, "weight", **growth, legend={"columns": 3})
```

One below the other, at the lower left end:

```python
ts.plot.means(
    chicks, "weight", **growth, legend={"position": "bottom left", "columns": 1}
)
```

A legend with numbers, as in [`survival`](survival.md#legend_numbers-statistics-in-the-legend), always has
one row for each group. For columns, also write `legend_numbers=False`.

### `legend=`: inside the plot

`"inside": True` places the legend in the plot, where it can cover data. The words are the corners and
sides, such as `"top left"`, `"left"` or `"center"`. `"border": True` draws a frame:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    legend={"position": "top left", "inside": True, "columns": 2, "border": True},
)
```

Two numbers are any other place in the plot. The first goes from left (0) to right (1), the second from
bottom (0) to top (1):

```python
ts.plot.means(
    chicks, "weight", **growth, legend={"position": (0.02, 0.6), "columns": 1}
)
```

### `texts=`: replace texts

| Key and value | Changes |
|---|---|
| `{"Week 8": "W8"}` | A tick label |
| `{"Number of subjects": "Patients"}` | The heading of the numbers below the axis |
| `{"N = {n}": "n={n}"}` | The number beside each group in the legend. `{n}` stands for the number |
| `{figure.notes[0]: ""}` | Removes the first note. The key is the whole note |

```python
safety.plot.means(
    advs,
    "AVAL",
    time="AVISIT",
    where=pressure,
    texts={"N = {n}": "n={n}", "Number of subjects": "Patients", "Week 8": "W8"},
)
```

### `size=`: width and height

This figure fits into one column of a journal:

```python
ts.plot.means(chicks, "weight", **growth, size=(3.5, 3))
```

### `save()`: a file for a journal

With `notes=False`, the file is exactly 6 by 4 inches. Copy the notes into your caption:

```{.python .skip}
figure = ts.plot.means(chicks, "weight", **growth, size=(6, 4))
figure.save("figure.png", dpi=600, notes=False)
figure.notes
```

### `decimal_mark=`: the decimal separator

```python
ts.plot.boxplot(liver, "albumin", by="stage", decimal_mark=",")
```

### `per_page=`: several pages

```python
patients.plot.swimmer("TRTDURM", per_page=6)
```

### Errors

A key that does not exist. The message suggests the closest name:

```{.python .error}
ts.plot.means(chicks, "weight", **growth, x_axis={"tick": "every 7"})
```

Dates that are still text. The message says how to convert them:

```{.python .error}
ts.plot.ecdf(pd.read_csv("data/adscreen.csv"), "RANDDT", id="USUBJID")
```

A parameter that this figure does not accept:

```{.python .error}
ts.plot.means(chicks, "weight", **growth, marks={"Death": {"day": "day"}})
```
