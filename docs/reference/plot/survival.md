{{signature}}

## See also

| | |
|---|---|
| [`survival`](../survival.md) | Kaplan-Meier estimates as a table |
| [`plot.cumulative_incidence`](cumulative_incidence.md) | Cumulative incidence with a competing event |
| [`plot.forest`](forest.md) | Forest plot: estimates with their intervals |
| [Change a figure](../figure.md) | Legend, axes, colors, texts and size: a method for each part |
| [Time to an event](../../guide/figures/time-to-event.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with one row for each subject, or a table of [`ts.survival`](../survival.md), so that
    the figure shows the same numbers as the table. `table.plot()` is a shorter way to write the
    latter.

    For such a table, set `time`, `event`, `by`, `where`, `time_unit`, `method` and `confidence`
    when you make the table, not here.

`time`
:   Column with the time to the event, or to the last contact for subjects without the event. A
    subject without a time is excluded, and a note counts them.

    - One column, for example `time="days"`. The axis shows the label of the column.
    - A dictionary with your own label, for example `time={"days": "Days since randomization"}`.

`event`
:   Condition that defines the event, for example `event={"died": 1}`. All other subjects are censored.
    Compare the number of events with your data: if the values are the wrong way round, the curve is
    wrong, but no error is raised.

    - If several values are the event, use a list, for example `{"DCSREAS": ["Death", "Lack of
      efficacy"]}`.
    - In ADaM data, the column `CNSR` is 0 for an event, so write `{"CNSR": 0}`.

`empty`
:   Meaning of an empty cell in the column of `event`. `"no"`: the event did not occur, for example
    an empty reason for discontinuation. Left out: unknown. The subject is excluded, and a note
    counts them.

`compare`
:   Reference group for the comparison, for example `compare="Chemotherapy"`. `True` uses the first
    group. The figure then also prints the hazard ratio with its interval and the p-value of the
    log-rank test. Requires `by`. With `panels`, each panel is analyzed separately.

    To show fewer curves, hide a group: [`.group("2", visible=False)`](../figure/legend-and-texts.md#group).
    The estimates do not change.

    A group of `total` or `pool` that shares subjects with the reference group is drawn, but not
    compared, and a note says so.

    For a table, use [`.compare()`](../compare.md) before `.plot()`. It can also adjust for other
    columns.

`at`
:   Time, or list of times, at which the figure prints the percent without the event with its interval, for
    example `at=[12, 24]`. The times are in the unit of the axis, so in months with `show_in="months"`. The
    texts are those of the table [`ts.survival`](../survival.md) with the same `at`. Where no subject was
    followed for that long, it prints `NE`. If everybody had the event before, it prints 0.

    With `one_minus=True`, it is the percent with the event. More than four times have no room beside the
    names: a warning says how to choose some of them. A table keeps its own `at` in `.plot()`.

`one_minus`
:   If `True`, draws the percent with the event, which rises from 0%. This is easier to read for
    rare events. If another event can occur first, use
    [`ts.plot.cumulative_incidence`](cumulative_incidence.md), because this curve would be too high.

`time_unit`
:   Unit of the time in the data: `"days"`, `"weeks"`, `"months"` or `"years"`. It labels the axis
    and sets suitable ticks, such as every 6 months. Default: the axis shows the label of the
    column.

`show_in`
:   Unit to convert the times to, for example `time_unit="days", show_in="months"`. Requires
    `time_unit`. A month has 30.4375 days, a year 365.25 days. The median in the legend is converted
    too.

`method`
:   Transformation used for the confidence intervals of the curve and the median. The curve does not
    change. When a curve reaches 0%, its band continues with the limits of the step before, as in R.

    - `"log-log"`: the default, as in SAS. The limits stay between 0% and 100%.
    - `"log"`: the default of the R package `survival`. An upper limit above 100% is cut.
    - `"plain"`: a symmetric interval. Not recommended near 0% and 100%.

`confidence`
:   Confidence level, between 0 and 1: `confidence=0.90` gives 90% intervals. It applies to the
    band, the median and the hazard ratio. Default: 0.95.

## Examples

`lung` contains 228 subjects with advanced lung cancer, one row for each. `adsl` and `adtte`
come from a simulated cancer trial with two treatments.

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
```

### `time=` and `event=`: one curve

`time` is the column with the time. `event` states which value means that the event occurred.
All other subjects were alive when last seen. They are censored and marked on the curve:

```python
ts.plot.survival(lung, time="days", event={"died": 1})
```

### `by=`: one curve for each group

```python
ts.plot.survival(lung, time="days", event={"died": 1}, by="sex")
```

### `compare=`: hazard ratio and p-value

Set the reference group. The hazard ratio compares the risk of the event at any time in the
other group with that in the reference group. The p-value comes from the log-rank test:

```python
ts.plot.survival(lung, time="days", event={"died": 1}, by="sex", compare="Men")
```

A hazard ratio below 1 means fewer events than in the reference group. With more than two groups, each one
is compared with the reference on its own: a Cox model and a log-rank test with the subjects of these two
groups. The p-values are not adjusted for the number of comparisons:

```python
ts.plot.survival(lung, time="days", event={"died": 1}, by="ecog", compare="0")
```

`pool` compares all other groups together with the reference:

```python
ts.plot.survival(
    lung,
    time="days",
    event={"died": 1},
    by="ecog",
    compare="0",
    pool={"1 or more": ["1", "2", "3"]},
)
```

### `at=`: survival at fixed times

The percent of subjects who are alive after 6, 12 and 24 months, with its 95% interval:

```python
ts.plot.survival(
    lung,
    time="days",
    event={"died": 1},
    by="sex",
    time_unit="days",
    show_in="months",
    at=[6, 12, 24],
).y_axis(label="Alive (%)")
```

[`.stats()`](#stats-which-results-are-printed) chooses among the times and writes other headings.

### `time_unit=` and `show_in=`: convert days to months

```python
ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", time_unit="days", show_in="months"
)
```

The time in weeks:

```python
ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", time_unit="days", show_in="weeks"
)
```

### With `ts.subject_data`

`ts.subject_data` contains the subjects and their treatment. `where` selects the rows of
`adtte`:

```python
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)
efficacy.plot.survival(
    adtte,
    time="AVAL",
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
    compare="Chemotherapy",
    time_unit="months",
)
```

### From a table: `.plot()`

A table of `ts.survival` has the method `.plot()`, so table and figure show the same numbers.
`.p_values()` adds the p-value to both:

```python
overall = efficacy.survival(
    adtte,
    time={"AVAL": "Overall survival"},
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
)
compared = overall.compare("Chemotherapy").p_values()
compared
```

```python
compared.plot().x_axis(label="Months", ticks="every 6")
```

The other methods of the table apply too. This comparison is stratified by the stage:

```python
overall.compare("Chemotherapy", strata="STAGE").plot().x_axis(label="Months")
```

### `.axis_table()`: the numbers below

`"at risk"` is the number of subjects just before this time, so a subject with an event at time 10 is still
counted at 10. `"events"` and `"censored"` are the numbers up to and including this time. The rows
therefore do not always add up to the size of the group. Here, two of five subjects have the time 10, one
of them with the event:

```python
five = pd.DataFrame({"time": [5, 10, 10, 20, 30], "died": [1, 1, 0, 1, 0]})
ts.plot.survival(five, time="time", event={"died": 1}).axis_table(
    "at risk", "events", "censored", at=[0, 10, 20, 30]
)
```

`"at risk (events)"` puts both numbers in one row for each group, so the table stays small. The events in
brackets are all events up to and including this time, and the heading says so:

```python
curves = overall.plot().x_axis(label="Months", ticks="every 6")
curves.axis_table("at risk (events)")
```

`"at risk (censored)"` does the same with the censored subjects. In journals, a bracket can also mean the events
between two times, so keep the word "cumulative" if you write your own heading:

```python
curves.axis_table({"at risk (events)": "No. at risk (cumulative deaths)"})
```

By default, only the number at risk stands below the curve, as most journals ask for.

### `.stats()`: which results are printed

Without a comparison, the figure prints the number of events and the median, the time at which
half of the subjects have had the event. A curve that stays above 50% has no median. Possible names are
`"events"`, `"median"`, `"hazard ratio"` and `"p"`, in the order that you want. A time of `at=[12, 24]` is
called `"at 12"` or `"at 24"`:

```python
compared.plot().stats("median", "hazard ratio")
```

A dictionary writes your own heading:

```python
ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", at=365
).stats("events", {"at 365": "Alive after 1 year, % (95% CI)"})
```

In a corner of the plot, with the names at the curves:

```python
compared.plot().stats("hazard ratio", "p", loc="upper right")
```

`.stats(visible=False)` prints none of them. `plot.results` always has all, not rounded.

### `.censored()` and `.medians()`: the marks on the curves

```python
curves.censored(marker="open circle", markersize=4).texts(
    {"Censored": "Lost to follow-up"}
)
```

What the mark means stands beside 0, 0. If a curve or a line lies there, it stands in the legend.

Without the marks and without the lines to the medians:

```python
curves.censored(visible=False).medians(visible=False)
```

A symbol for each group. A note then explains them, because there is no common key:

```python
curves.group("Chemotherapy", marker="circle").group("New drug", marker="triangle")
```

### `.bands()` and `.intervals()`: the confidence intervals

A band for each curve. With more than two or three groups the bands overlap:

```python
curves.bands()
```

Vertical lines at a few times are easier to read then. The lines of the groups stand beside each other:

```python
curves.intervals(at=[6, 12, 18, 24]).censored(visible=False)
```

### `confidence=`: the confidence level

The level applies to the bands and to the interval of the median:

```python
efficacy.plot.survival(
    adtte,
    time="AVAL",
    event={"CNSR": 0},
    where={"PARAMCD": "PFS"},
    confidence=0.90,
).bands()
```

### `method=`: the interval method

Three methods are available. They differ most in small groups. The default is `"log-log"`, as in
SAS:

```python
few = {"time": "days", "event": {"died": 1}, "where": {"ecog": 2}}
ts.plot.survival(lung, method="log-log", **few).bands()
```

`"log"` is the default of the R package survival:

```python
ts.plot.survival(lung, method="log", **few).bands()
```

`"plain"` is the interval without a transformation:

```python
ts.plot.survival(lung, method="plain", **few).bands()
```

### `one_minus=`: the probability of an event

The curve starts at 0% and rises:

```python
overall.plot(one_minus=True).x_axis(label="Months")
```

### Show only some curves

Hide a group. The estimates do not change, and the comparison with the reference group stays:

```python
status = ts.plot.survival(
    lung, time="days", event={"died": 1}, by="ecog", compare="0"
)
status.group("1", visible=False).group("3", visible=False)
```

### `empty=`: count empty cells as no event

In this trial, `DCSREAS` is the reason why a subject stopped. It is empty for subjects who
completed the trial. `empty="no"` states that these subjects did not have the event:

```python
trial = pd.read_csv("data/adsl.csv")
reasons = [*trial["DCSREAS"].dropna().unique()]
ts.plot.survival(
    trial,
    time="TRTDURD",
    event={"DCSREAS": reasons},
    empty="no",
    by="TRT01A",
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    time_unit="days",
).y_axis(label="Still in treatment (%)")
```

### Errors

A number that requires a comparison:

```{.python .error}
overall.plot().stats("median", "hazard ratio")
```

A percent at a certain time requires the time:

```{.python .error}
overall.plot().stats("median", "at 12")
```

A table already contains its data. Set these parameters when you create the table:

```{.python .error}
overall.plot(time="AVAL")
```

A part that this figure does not have:

```{.python .error}
overall.plot().boxes(color="gray")
```
