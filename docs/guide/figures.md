# Figures

Figures use the same data, conditions and labels as tables. Name the columns, and the package calculates
the statistics, draws the figure and adds the footnotes.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)

patients.plot.waterfall(
    value="BESTCHG",
    color="BOR",
    levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]},
    y_axis={"label": "Best change in tumor size (%)"},
)
```

Each bar is one patient. The data of these 160 patients are simulated.

There are two ways to create a figure:

- `patients.plot.waterfall(...)` uses the population that you defined once.
- `ts.plot.waterfall(data, ...)` uses any data frame. [This is shorter for an
  article](#use-it-for-an-article).

Survival tables, comparisons and models also have a `.plot()` method.

## Choose a figure

| Purpose | Figures |
|---|---|
| [Time to an event](figures/time-to-event.md) | [`survival`](../reference/plot/survival.md), [`cumulative_incidence`](../reference/plot/cumulative_incidence.md), [`hazard`](../reference/plot/hazard.md) |
| [Size of an effect](figures/effects.md) | [`forest`](../reference/plot/forest.md), [`dots`](../reference/plot/dots.md), [`volcano`](../reference/plot/volcano.md), [`butterfly`](../reference/plot/butterfly.md) |
| [Tumor response in oncology trials](figures/cancer.md) | [`waterfall`](../reference/plot/waterfall.md), [`swimmer`](../reference/plot/swimmer.md), [`spider`](../reference/plot/spider.md) |
| [Values over time](figures/over-time.md) | [`means`](../reference/plot/means.md), [`lines`](../reference/plot/lines.md), [`concentration`](../reference/plot/concentration.md), [`states`](../reference/plot/states.md) |
| [Counts and distributions](figures/counts.md) | [`bars`](../reference/plot/bars.md), [`radar`](../reference/plot/radar.md), [`histogram`](../reference/plot/histogram.md), [`boxplot`](../reference/plot/boxplot.md), [`ecdf`](../reference/plot/ecdf.md), [`heatmap`](../reference/plot/heatmap.md) |
| [Relationship between two variables](figures/two-numbers.md) | [`scatter`](../reference/plot/scatter.md), [`pairs`](../reference/plot/pairs.md), [`bland_altman`](../reference/plot/bland_altman.md), [`dose_response`](../reference/plot/dose_response.md), [`roc`](../reference/plot/roc.md), [`qq`](../reference/plot/qq.md) |
| [Laboratory values](figures/laboratory.md) | [`shift`](../reference/plot/shift.md), [`hys_law`](../reference/plot/hys_law.md) |
| [Individual patients](figures/one-subject.md) | [`timeline`](../reference/plot/timeline.md), [`profile`](../reference/plot/profile.md) |
| [Patient flow, overlap and missing data](figures/flow.md) | [`flow`](../reference/plot/flow.md), [`sankey`](../reference/plot/sankey.md), [`sunburst`](../reference/plot/sunburst.md), [`venn`](../reference/plot/venn.md), [`upset`](../reference/plot/upset.md), [`missing`](../reference/plot/missing.md) |

## Change the appearance

Most figures share these parameters. The names of groups, categories and columns in the code are
examples:

| Setting | Code |
|---|---|
| Colors | `colors={"CR": "#1b7f5a"}` |
| Line types | `line_types={"Placebo": "dotted", "Drug": "solid"}`. Also `"dashed"`, `"dash-dot"` and `"long dash"` |
| Symbols | `symbols={"Placebo": "circle", "Drug": "triangle"}` |
| Order and labels of the categories | `levels={"BOR": ["CR", "PR", "SD", "PD"]}` |
| [Tick marks](#tick-marks-on-an-axis), label and range of an axis | `x_axis={"ticks": "every 3", "label": "Months", "min": 0, "max": 24}` |
| [Dates](#dates-on-an-axis) | `x_axis={"ticks": "every 3 months", "min": "2024-01-01"}` |
| Logarithmic axis | `y_axis={"scale": "log"}` |
| Visits at equal distances | `x_axis={"scale": "steps"}` |
| Reference lines with a label | `x_lines={12: "End of dosing"}`, `y_lines={0: ""}` |
| One panel per category | `panels="SEX"` |
| Numbers below the axis | `numbers_below=["at risk", "events"]` |
| [Legend](#position-of-the-legend) | `legend="top right"`, `legend={"position": "right", "title": "Treatment"}`, or `False` for no legend |
| Size in inches | `size=(7.2, 3.9)` |
| Decimal comma | `decimal_mark=","` |

For any other change, `figure.axes` gives access to the Matplotlib axes.

## Position of the legend

By default, the legend is below the figure. One or two words place it on another side. The first word is
the side, the second aligns the legend on that side:

| `legend=` | Position |
|---|---|
| `"bottom"`, `"top"` | Below or above the plot, centered |
| `"bottom left"`, `"bottom right"`, `"top left"`, `"top right"` | Below or above the plot, at its left or right end |
| `"left"`, `"right"` | Beside the plot, from the top |
| `"left center"`, `"left bottom"`, `"right center"`, `"right bottom"` | Beside the plot, at the middle or the lower end |

A dictionary sets the arrangement too. `"columns": 2` prints two entries side by side in each row, and
`"rows": 1` all of them in one row. The rows are filled from left to right.
[More examples](../reference/plot/index.md#legend-rows-and-columns). `"title": "Diet"`
gives the legend a title, and `"title": ""` removes the one it has.
[More on titles](../reference/plot/index.md#the-title-of-the-legend). This legend has a title and two columns:

```python
chicks = pd.read_csv("data/chicks.csv")
ts.plot.means(
    chicks,
    "weight",
    time="day",
    by="diet",
    id="chick",
    x_axis={"label": "Day"},
    y_axis={"label": "Weight (g)"},
    legend={
        "title": "Diet",
        "position": "top left",
        "inside": True,
        "columns": 2,
        "border": True,
    },
)
```

`"inside": True` places the legend in the plot. It can then cover data, so choose a corner without lines.
For any other place, write two numbers instead of a word:

| `"position"` | Place in the plot |
|---|---|
| `(0, 1)`, `(0.5, 1)`, `(1, 1)` | Top left, top center, top right |
| `(0, 0.5)`, `(0.5, 0.5)`, `(1, 0.5)` | Middle left, center, middle right |
| `(0, 0)`, `(0.5, 0)`, `(1, 0)` | Bottom left, bottom center, bottom right |

The first number goes from left to right, the second from bottom to top, as in Matplotlib. The numbers
position the whole legend, so it never leaves the plot: `0.5` centers it, `1` puts its right edge at the
right edge of the plot. Any value between works, for example `(0.98, 0.6)`.

## Tick marks on an axis

Tick marks are the short lines on an axis with a number beside them. Without a setting, the figure chooses
them. To choose them yourself, write `"ticks"` in `x_axis` or `y_axis`.

`"every 6"` puts a mark at 0, 6, 12, 18 and so on, up to the end of the axis. The 6 counts in the unit of
the axis: 6 months if the times are months, 6 days if they are days. In this example, the times are months:

```python
adtte = pd.read_csv("data/cancer_adtte.csv")
overall = patients.survival(
    adtte, time={"AVAL": "Survival"}, event={"CNSR": 0}, where={"PARAMCD": "OS"}
)
overall.plot(x_axis={"ticks": "every 6", "label": "Months"})
```

There are five ways to write the marks:

| You want | You write | Read it as | Marks |
|---|---|---|---|
| The same distance everywhere | `"every 6"` | A mark every 6 | 0, 6, 12, 18, 24, 30 |
| A start and an end | `"0 to 24 by 6"` | From 0 to 24, in steps of 6 | 0, 6, 12, 18, 24 |
| Closer marks at the start | `"0, 3, 6 to 24 by 6"` | 0 and 3, then from 6 to 24 in steps of 6 | 0, 3, 6, 12, 18, 24 |
| Only certain numbers | `[0, 3, 12, 24]` | Only these | 0, 3, 12, 24 |
| Your own words | `{"Start": 0, "1 year": 12, "2 years": 24}` | "Start" at 0, "1 year" at 12, "2 years" at 24 | Start, 1 year, 2 years |

In the third way, a comma separates the parts. Each part is one number or a range. In place of a list, a
`range` of Python works too: `range(0, 25, 6)`.

In a survival figure, the numbers below the curves stand at the same marks. Here they are closer at the
start, where most patients are still at risk:

```python
overall.plot(x_axis={"ticks": "0, 3, 6 to 24 by 6", "label": "Months"})
```

With your own words:

```python
overall.plot(x_axis={"ticks": {"Start": 0, "1 year": 12, "2 years": 24}, "label": ""})
```

`"min"` and `"max"` set where the axis starts and ends. This axis ends at 24 months, with a mark every 3:

```python
overall.plot(x_axis={"ticks": "every 3", "max": 24, "label": "Months"})
```

- If the times are days and you want months, convert them with `time_unit="days", show_in="months"`. Then
  `"every 6"` means 6 months. [Example](../reference/plot/survival.md#time_unit-and-show_in-convert-days-to-months).
- `"every 6 months"` is only for an axis of [dates](#dates-on-an-axis). On an axis of numbers, write
  `"every 6"`.
- The marks also work for `y_axis`: `y_axis={"ticks": "every 25"}`.

## Dates on an axis

If a column contains dates, the axis is a calendar. This works in
[`scatter`](../reference/plot/scatter.md), [`ecdf`](../reference/plot/ecdf.md),
[`histogram`](../reference/plot/histogram.md), [`swimmer`](../reference/plot/swimmer.md) and
[`timeline`](../reference/plot/timeline.md), and for the visits (`time`) in
[`means`](../reference/plot/means.md), [`lines`](../reference/plot/lines.md),
[`boxplot`](../reference/plot/boxplot.md) and [`concentration`](../reference/plot/concentration.md).

Dates in a CSV file are text at first. `parse_dates` converts them:

```python
screening = pd.read_csv("data/adscreen.csv", parse_dates=["RANDDT"])
randomized = screening[screening["RANDDT"].notna()]
ts.plot.ecdf(
    randomized,
    "RANDDT",
    id="USUBJID",
    x_axis={"label": "Date of randomization"},
    y_axis={"label": "Cumulative percent of subjects"},
)
```

In a data frame that you already have, convert the column: `df["RANDDT"] =
pd.to_datetime(df["RANDDT"])`, or in Polars `pl.col("RANDDT").str.to_date()`.

The ticks are at the start of a year, month, week or day, whichever fits the period and the width of the
figure. The year is printed below the first label, and again where it changes. If there is no room for
all labels, some ticks have none.

To choose the ticks, the limits and the form of the labels yourself, use `x_axis`. `x_lines` draws a line
at a date:

```python
ts.plot.ecdf(
    randomized,
    "RANDDT",
    id="USUBJID",
    x_axis={
        "label": "Date of randomization",
        "ticks": "every 6 months",
        "min": "2012-07-01",
        "max": "2014-12-31",
        "format": "%b %Y",
    },
    x_lines={"2013-07-01": "After one year"},
)
```

- Write a date as `"2013-07-01"`, or use a date object of Python.
- `"ticks"` accepts `"every month"`, `"every 3 months"`, `"every 2 weeks"`, `"every 10 days"`, `"every
  year"`, or a list of dates. Weeks start on Monday.
- `"format"` uses the [codes of Python](https://docs.python.org/3/library/datetime.html#format-codes):
  `"%d %b %Y"` prints 01 Jul 2013.

If the dates have a time, the axis shows hours too, for example for samples of blood over one or two days:
[hours and clock times](../reference/plot/index.md#ticks-and-format-hours-and-clock-times).

All other figures need numbers. If they receive a date, the message says how to calculate the days:
`df["days"] = df["end"] - df["start"]`. Such a difference between two dates is used as a number of days,
in tables too.

## Save a figure

```{.python .skip}
figure = patients.plot.waterfall(value="BESTCHG")
figure.save("figure.png")
figure.save("figure.pdf")
figure.save("figure.svg")
```

`figure.numbers` contains the values that are drawn, and `figure.notes` the footnotes. To add a title and page layout, see
[Figures on a page](files.md#figures).

## Use it for an article

Any data frame works without `subject_data`. Name the columns in the call:

```python
chicks = pd.read_csv("data/chicks.csv")
ts.plot.means(
    chicks,
    "weight",
    time="day",
    by="diet",
    id="chick",
    x_axis={"label": "Day"},
    y_axis={"label": "Weight (g)"},
)
```

## Parameters

All figures and their parameters: [API reference](../reference/plot/index.md).
