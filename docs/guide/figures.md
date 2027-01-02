# Figures

Figures use the same data, conditions and labels as tables. Name the variables, and the package calculates
the statistics, draws the figure and adds the footnotes.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"BESTCHG": "Best change in tumor size (%)", "BOR": "Best response"},
)
patients.plot.waterfall("BESTCHG", color="BOR")
```

Polars works the same: write `import polars as pl` and `pl.read_csv`. Where the programs differ, you
see two tabs.

Each bar is one subject. The data of these 160 subjects are simulated.

There are two ways to create a figure:

- `patients.plot.waterfall(...)` uses the population that you defined once.
- `ts.plot.waterfall(data, ...)` uses any data frame. [This is shorter for an
  article](#use-it-for-an-article).

A table with a comparison in subgroups, or with a model, is a forest plot with one more line:
[`ts.plot.forest(table)`](../reference/plot/forest.md).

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
| [Individual subjects](figures/one-subject.md) | [`timeline`](../reference/plot/timeline.md), [`profile`](../reference/plot/profile.md) |
| [Patient flow, overlap and missing data](figures/flow.md) | [`flow`](../reference/plot/flow.md), [`sankey`](../reference/plot/sankey.md), [`sunburst`](../reference/plot/sunburst.md), [`venn`](../reference/plot/venn.md), [`upset`](../reference/plot/upset.md), [`missing`](../reference/plot/missing.md) |

## Change the appearance

Each part of a figure has a name, and the name is also the method that changes it. Write the methods one
after the other. The later one wins:

```python
adtte = pd.read_csv("data/cancer_adtte.csv")
plot = (
    patients.plot.survival(
        adtte, time="AVAL", event={"CNSR": 0}, where={"PARAMCD": "OS"}
    )
    .x_axis(label="Months", ticks="every 6")
    .y_axis(label="Alive (%)")
    .group("Chemotherapy", color="gray")
    .add_refline(x=12, label="1 year")
)
plot
```

**Write `plot = ` in front.** A method gives a new figure and leaves the old one as it was. So `plot.grid()` on a
line of its own changes nothing, and `plot = plot.grid()` does.

A method that begins with `add_` puts something new into the figure.

| You want to change | You write |
|---|---|
| Color, [line and symbol](figures/line-styles.md) of one group | `.group("Placebo", color="gray", linestyle="dotted", marker="circle")` |
| [Tick marks](#tick-marks-on-an-axis), label and range of an axis | `.x_axis(label="Months", ticks="every 3", limits=(0, 24))` |
| Turned labels | `.x_axis(rotation=45)` |
| Logarithmic axis | `.y_axis(scale="log")` |
| Visits at equal distances | `.x_axis(scale="equal")` |
| Grid | `.grid()`, `.grid(axis="y")`, `.minor_grid()`, `.grid(visible=False)` |
| A line at a value | `.add_refline(x=12, label="End of dosing")` |
| [Legend](#position-of-the-legend) | `.legend("upper right", title="Treatment")`, `.legend(visible=False)` |
| Numbers below the axis | `.axis_table("at risk", "events")` |
| Compare the groups | `.add_comparison("p-value", reference="Placebo")` |
| A line below the notes | `.add_footnote("Source: ADSL.")` |
| Letters | `.font("Arial", fontsize=8)` |
| Size | `.layout(width="89mm")` |
| Other words, decimal comma | `.replace_text({"Number at risk": "Patients at risk"})`, `.formats(decimal_mark=",")` |

[The layout of a figure](figures/layout.md) is a picture in which you can point at each part and read its
name. The [API reference](../reference/plot/index.md) shows every method with examples.

Order and labels of the groups, and one panel for each category, belong to the call of the figure:
`levels={"BOR": ["CR", "PR", "SD", "PD"]}` and `panels="SEX"`. With `pages="SEX"`, each category has a
picture of its own, and in a PDF, Word, RTF or Excel file a page or sheet of its own:

```python
patients.plot.waterfall("BESTCHG", pages="SEX", labels={"SEX": "Sex"})
```

For the few things without a method,
[`customize`](../reference/figure/the-whole-figure.md#customize) gives your function the Matplotlib axes.

## One look for all figures

`.theme("journal")` gives a figure the look of an article: Times New Roman, and `.title("Figure 1", "Survival by sex")` on
one line below the figure, with only the number in bold. `.theme("clinical")` is the default. For your own rules for letters, colors and lines, write a function once:

```python
def our_look(plot):
    return (
        plot.font("Arial", fontsize=8)
        .borders(linewidth=0.7)
        .grid(visible=False)
        .group("Chemotherapy", color="gray")
    )


patients.plot.waterfall("BESTCHG").pipe(our_look)
```

For one theme in all figures of a study, write `patients.plot_theme("journal")`.
For one color for each treatment, add `colors={"Chemotherapy": "gray"}` there.
[More on themes](../reference/figure/the-whole-figure.md#theme).

A theme changes the look and never the numbers. It cannot add an interval or a mean that the figure does not have.

## Methods that you get without a setting

The notes below a figure name the methods. Without a setting, these are:

| Figure | Method | To change it |
|---|---|---|
| `survival` | Kaplan-Meier, 95% confidence interval with the log-log method. Hazard ratio: Cox model, Efron method for ties | `.add_comparison("hazard ratio (ci)", reference="Placebo", strata="STAGE")`. For covariates, take a [table](survival.md) |
| `cumulative_incidence` | Aalen-Johansen, Gray's test, Fine and Gray model | |
| `boxplot` | Quartiles as SAS calculates them. Whiskers end at the last value within 1.5 times the interquartile range | `whiskers="min, max"`, `whiskers="p5, p95"` |
| `means` | Mean with the 95% t interval | `stats="mean (sd)"`, `stats="median (q1, q3)"` |
| `bars` | Percent of each group, Wilson interval | `denominator=`, `percent_ci=` |
| `dots` | Percent of each group. The interval of a difference: Newcombe | `.add_comparison("difference (wald ci)", reference="Placebo")` |
| `scatter` | Pearson correlation | `correlation="spearman"` |

Where SAS and R disagree, [this table](proof.md#where-we-differ-from-sas-or-r) shows which one we
follow.

## Put figures together

`ts.plot.combine([[a, b], [c]], letters=True)` puts several figures into one, with the letters A, B and C.
[Several figures in one](figures/combine.md).

## Position of the legend

Without a setting, the legend stands below the plot, centered. `.legend()` puts it somewhere else:

| You write | Place |
|---|---|
| `.legend("bottom")`, `.legend("top")` | Below or above the plot, centered |
| `.legend("left")`, `.legend("right")` | Beside the plot |
| `.legend("upper left")`, `"upper center"`, `"upper right"` | In the plot, at the top |
| `.legend("center left")`, `"center"`, `"center right"` | In the plot, at half its height |
| `.legend("lower left")`, `"lower center"`, `"lower right"` | In the plot, at the bottom |
| `.legend((0.98, 0.6))` | In the plot, at a place between |
| `.legend("lines")` | No legend: each name at its line, if all have room there |
| `.legend("upper right", border=True)` | With a line around it |
| `.legend(visible=False)` | No legend |

This legend has a title and two columns:

```python
chicks = pd.read_csv("data/chicks.csv")
growth = ts.plot.means(
    chicks,
    "weight",
    x="day",
    by="diet",
    id="chick",
    labels={"weight": "Weight (g)", "day": "Day"},
)
growth.legend("upper left", title="Diet", ncols=2)
```

A legend in the plot can cover data. A warning then says so, and you can choose
another corner.

The two numbers go from left to right and from bottom to top. `(0, 0)` is the lower left corner of the plot
and `(1, 1)` the upper right one. The whole legend always stays in the plot: `1` puts its right edge at
the right edge of the plot, and `0.5` centers it.

## Tick marks on an axis

Tick marks are the short lines on an axis with a number beside them. Without a setting, the figure chooses
them. To choose them yourself, write `ticks=` in `.x_axis()` or `.y_axis()`.

`"every 6"` puts a mark at 0, 6, 12, 18 and so on, up to the end of the axis. The 6 counts in the unit of
the axis: 6 months if the times are months, 6 days if they are days. In this example, the times are months:

```python
overall = patients.plot.survival(
    adtte, time="AVAL", event={"CNSR": 0}, where={"PARAMCD": "OS"}
)
overall.x_axis(label="Months", ticks="every 6")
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
start, where most subjects are still at risk:

```python
overall.x_axis(label="Months", ticks="0, 3, 6 to 24 by 6")
```

With your own words:

```python
overall.x_axis(label="", ticks={"Start": 0, "1 year": 12, "2 years": 24})
```

`minor_ticks=` puts short marks without a number between the others. `2` puts two between each pair, so here
one stands at each month:

```python
overall.x_axis(label="Months", ticks="every 3", minor_ticks=2)
```

`limits=` sets where the axis starts and ends. This axis ends at 24 months, with a mark every 3. It
changes the view only. The curves and all statistics still use every subject:

```python
overall.x_axis(label="Months", ticks="every 3", limits=(0, 24))
```

If the times are days and you want months, convert them with `time_unit="days", display_unit="months"`. Then
`"every 6"` means 6 months. [Example](../reference/plot/survival.md#time_unit-and-display_unit-another-unit-of-time).
`"every 6 months"` is only for an axis of [dates](#dates-on-an-axis).

## Dates on an axis

If a variable contains dates, the axis is a calendar. This works in
[`scatter`](../reference/plot/scatter.md), [`ecdf`](../reference/plot/ecdf.md),
[`histogram`](../reference/plot/histogram.md), [`swimmer`](../reference/plot/swimmer.md) and
[`timeline`](../reference/plot/timeline.md), and for the visits in
[`means`](../reference/plot/means.md), [`lines`](../reference/plot/lines.md),
[`boxplot`](../reference/plot/boxplot.md) and [`concentration`](../reference/plot/concentration.md).

Dates in a CSV file are text at first. `parse_dates` converts them, in Polars
`try_parse_dates`:

=== "pandas"

    ```python
    screening = pd.read_csv("data/adscreen.csv", parse_dates=["RANDDT"])
    randomized = screening[screening["RANDDT"].notna()]
    ```

=== "Polars"

    ```python
    screening = pl.read_csv("data/adscreen.csv", try_parse_dates=True)
    randomized = screening.drop_nulls("RANDDT")
    ```

```python
enrolled = ts.plot.ecdf(
    randomized, "RANDDT", id="USUBJID", labels={"RANDDT": "Date of randomization"}
).y_axis(label="Randomized subjects (%)")
enrolled
```

In a data frame that you already have, convert the variable: `df["RANDDT"] =
pd.to_datetime(df["RANDDT"])`, or in Polars `pl.col("RANDDT").str.to_date()`.

The ticks are at the start of a year, month, week or day, whichever fits the period and the width of the
figure. The year is printed below the first label, and again where it changes.

You can choose the ticks, the limits and the form of the labels yourself, and put a line at a date:

```python
enrolled.x_axis(
    ticks="every 6 months", limits=("2012-07-01", "2014-12-31"), format="%b %Y"
).add_refline(x="2013-07-01", label="After one year")
```

- Write a date as `"2013-07-01"`, or use a date object of Python.
- `ticks=` accepts `"every month"`, `"every 3 months"`, `"every 2 weeks"`, `"every 10 days"`, `"every
  year"`, or a list of dates. Weeks start on Monday.
- `format=` uses the [codes of Python](https://docs.python.org/3/library/datetime.html#format-codes):
  `"%d %b %Y"` prints 01 Jul 2013.

All other figures need numbers. If they receive a date, the message says how to calculate the days:
`df["days"] = df["end"] - df["start"]`. Such a difference between two dates is used as a number of days,
in tables too.

## Save a figure

```{.python .skip}
plot.save("figure.pdf")
plot.save("figure.png")
plot.save("figure.svg")
```

`plot.numbers` contains the values that are drawn, `plot.results` the statistics, and `plot.notes` the
footnotes. To add a title and page layout, see [Figures on a page](files.md#figures).

## Use it for an article

Any data frame works without `subject_data`. Name the variables in the call. A journal column is often 89 mm wide.
The letters keep their size, so here the numbers below the axis have no room and are hidden:

```python
(
    growth.layout(width="89mm")
    .font(fontsize=7)
    .x_axis(ticks="every 7")
    .axis_table(visible=False)
)
```

## Parameters

All figures and their parameters: [API reference](../reference/plot/index.md).
