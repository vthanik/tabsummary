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
| `figure.axes`, `figure.pages` | The matplotlib axes and figures, for your own changes |
| `tr.figure(figure)` | Put the figure on a page with a title in PDF, Word or RTF, with the package `tabreport` |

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

`out_of`
:   Data frame with all subjects, one row each: `out_of=adsl`. Use it if `data` does not contain the
    groups, or lacks the subjects without an event. The two are joined on the `id` column. Not
    needed after `ts.subject_data`.

`where`
:   Selects rows of the data. Default: all rows.

    - The column has one value, for example `{"PARAMCD": "SYSBP"}` for the systolic blood pressure.
    - The column has one of several values, for example `{"AVISIT": ["Week 8", "Week 16"]}` for two
      visits.
    - A numeric comparison with `>`, `>=`, `<` or `<=`, for example `{"AGE": ">=65, <75"}`. A comma
      joins two of them.
    - The cell is empty, for example `{"DTHMONTH": None}` for subjects without a month of death.

    If you name several columns, all conditions must be true.

`levels`
:   Order and names of the values of a column: groups, visits, the values of `panels` and those in
    `marks`.

    - A list sets the order, for example `{"TRT01A": ["Placebo", "Low Dose", "High Dose"]}`.
    - A dictionary also renames, for example `{"SEX": {"Women": "F", "Men": "M"}}`. The new name comes
      first, then the value in the data.
    - A list inside this dictionary combines values, for example `{"TRT01A": {"Placebo": "Placebo",
      "Any dose": ["Low Dose", "High Dose"]}}`.

    A value that you do not list is excluded, and a note counts it, so you can also use `levels` to
    select groups. `colors`, `line_types` and `symbols` refer to the new names.

`pool`
:   Adds a group that combines others: `pool={"Any dose": ["Low Dose", "High Dose"]}`. The original
    groups stay in the figure. To replace them, use `levels`.

`total`
:   Adds a group with all subjects. `True` labels it `Total`; a string is your own label:
    `total="All patients"`.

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
:   Settings of the horizontal axis, as a dictionary with any of these keys. `"log"` is short for
    `{"scale": "log"}`.

    - `"label"`: axis label.
    - `"ticks"`: positions of the ticks. The numbers are in the unit of the axis, so `"every 6"` is
      every 6 months if the times are months. Write an interval, `"every 6"`; a sequence, `"0 to 24
      by 6"`, with additional positions after a comma, `"0 to 12 by 3, 24"`; a list, `[0, 6, 12]`;
      or a dictionary with your own tick labels, `{"Start": 0, "One year": 12}`. For dates:
      `"every month"`, `"every 3 months"`, `"every 2 weeks"`, `"every 10 days"`, `"every year"`, or a
      list of dates. [All ways, with examples](../../guide/figures.md#tick-marks-on-an-axis).
    - `"min"` and `"max"`: axis limits. Values outside are not drawn, and in many figures a note
      counts them. For dates, a text such as `"2024-01-31"`, or a date object.
    - `"format"`: only for dates, how a label is written, in the codes of Python: `"%d %b %Y"` prints
      31 Jan 2024. Default: the month or day, with the year below it where it changes.
    - `"scale"`: `"linear"` (default) or `"log"`. A log axis cannot show 0 or negative values. For the
      visits in `means`, `lines` and `boxplot` also `"steps"`, which puts all visits at the same
      distance from each other. [Example](means.md#x_axisscale-steps-visits-at-equal-distances).
    - `"base"`: base of a log axis. With `2`, the ticks are at 1, 2, 4 and 8. Default: 10.
    - `"show"`: number format of the ticks, `"number"` (default), `"percent"` (0.2 is shown as 20%),
      or for a log axis `"power"` (10²) or `"exponent"` (2).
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
:   Column that splits the figure into panels, one for each value: `panels="SEX"`. All panels share
    the same axes. Their order and names come from `levels`.

`panel_columns`
:   Number of panels in a row: `panel_columns=2`. The default is up to three, or two in figures with
    wide panels. Not in `ts.plot.heatmap` and `ts.plot.forest`, which draw all panels in one row.

`marks`
:   Symbols for events, in figures with a lane, a bar or a line for each subject. The key is the
    name in the legend, the value a dictionary: `{"Death": {"day": "DTHMONTH", "symbol":
    "square"}}`, where `DTHMONTH` is the column with the month of death. The legend also shows the
    number of subjects. All keys of the inner dictionary are optional:

    - `"day"`: column with the time of the event, in the unit of the figure. An empty cell means no
      event. Without `"day"`, the symbol is placed at the end of the lane. If the bars are drawn from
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
:   Rows of numbers below the time axis, one row for each group. `False` removes them.

    - Means and box plots: statistics as in [`.stats()`](../stats.md), for example `["n", "mean
      (sd)"]`. Default: `"n"`, the number of subjects at each visit.
    - Survival and cumulative incidence: `"at risk"`, `"events"` and `"censored"` (cumulative
      numbers). Default: `"at risk"`.
    - Bars: `"n"`, `"n/N"` or `"n (%)"`, below upright bars. Default: no rows.
    - A dictionary sets the headings, for example `{"at risk": "Still in the trial"}`. The key is the
      name of the numbers, the value your text.

`legend`
:   Position of the legend, as a word or a dictionary. `False` removes it. The legend covers no data,
    unless you place it in the plot. [Examples](#legend-the-position-of-the-legend).

    - A word is the side: `"bottom"` (default), `"top"`, `"left"` or `"right"`. A second word aligns
      the legend on that side: `"top right"` is above the plot, at its right end, and `"right center"`
      beside the plot, at the middle of its height.
    - A dictionary has any of these keys: `"position"`, the words above; `"columns"`, how many entries
      stand side by side, or `"rows"`, how many rows there are; `"border"`, `True` for a frame; and
      `"inside"`, `True` for a legend in the plot. For example `{"position": "right", "columns": 2}`.
    - In the plot, `"position"` can also be two numbers from 0 to 1, for example `(0.02, 0.6)`.

`texts`
:   Replaces any text of the figure: `texts={"Placebo": "Control"}`. The key is the text as printed,
    the value the new text. An empty string removes a note.

`size`
:   Width and height in inches: `size=(7.2, 3.9)`, which is the default of most figures and fits the
    page of a report. The font size does not change, so a larger figure has more room.

`decimal_mark`
:   Decimal separator of all printed numbers: `","` shows 1,5 instead of 1.5.

`per_page`
:   Maximum number of rows or subjects on a page: `per_page=10`. The others continue on the next
    page with the same axes. Default: 20.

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

### `x_axis=` and `y_axis=`: the axes

`"label"` is the title of the axis. `"ticks"` sets the positions of the tick marks. The number is in the
unit of the axis. Here the axis shows days, so `"every 7"` is one mark for each week:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    x_axis={"label": "Age (days)", "ticks": "every 7"},
    y_axis={"label": "Weight (g)"},
)
```

`"min"` and `"max"` are the limits of the axis. `"ticks"` can also contain a range, and single
positions after a comma:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    x_axis={"ticks": "0 to 14 by 7, 21"},
    y_axis={"min": 0, "max": 300, "ticks": "0 to 300 by 100"},
)
```

A list sets the positions, and a dictionary also your own labels:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    x_axis={"ticks": {"Born": 0, "1 week": 7, "2 weeks": 14, "3 weeks": 21}},
    y_axis={"ticks": [50, 100, 200]},
)
```

[Tick marks on an axis](../../guide/figures.md#tick-marks-on-an-axis) has a table of all ways.

### `"ticks"`, `"min"`, `"max"` and `"format"`: dates

A column of dates gives a calendar axis in the figures listed in
[Dates on an axis](../../guide/figures.md#dates-on-an-axis). Without settings, the ticks are chosen for
you:

```python
screening = pd.read_csv("data/adscreen.csv", parse_dates=["RANDDT"])
screening = screening[screening["RANDDT"].notna()]
ts.plot.ecdf(screening, "RANDDT", id="USUBJID")
```

With settings:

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

### `size=`: width and height

Width and height in inches. This figure fits into one column of a journal:

```python
ts.plot.means(chicks, "weight", **growth, size=(3.5, 3))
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
