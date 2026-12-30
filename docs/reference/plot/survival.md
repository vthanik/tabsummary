{{signature}}

## See also

| | |
|---|---|
| [`survival`](../survival.md) | Kaplan-Meier estimates as a table |
| [`plot.cumulative_incidence`](cumulative_incidence.md) | Cumulative incidence with a competing event |
| [`plot.forest`](forest.md) | Forest plot: estimates with their intervals |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Time to an event](../../guide/figures/time-to-event.md) | User guide |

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
    group. The legend then also shows the hazard ratio with its interval and the p-value of the
    log-rank test. Requires `by`. With `panels`, each panel is analyzed separately.

    A group of `total` or `pool` that shares subjects with the reference group is drawn, but not
    compared, and a note says so.

    For a table, use [`.compare()`](../compare.md) before `.plot()`. It can also adjust for other
    columns.

`groups`
:   Names of the groups to draw, for example `groups=["0", "1"]`. Default: all groups. The selection
    does not change the estimates. With `compare`, the reference group is always drawn, so
    `compare="0", groups=["2"]` shows two curves.

`bands`
:   If `True`, draws the confidence interval of each curve as a band. With more than two or three
    groups the bands overlap. When a curve reaches 0%, the band continues with the limits of the
    step before, as in R.

`bars_at`
:   Times at which a vertical bar shows the confidence interval of each curve: `bars_at=[6, 12, 24]`, in
    the unit of the axis. The bars of the groups stand beside each other. A note names the times and the
    groups without an interval, for example because nobody had the event yet.

`medians`
:   If `True`, a dotted line marks the median survival time. A curve that stays above 50% has no
    median.

`censored`
:   If `True`, marks each censored subject on the curve. Choose the mark with `symbols`.

    The key "Censored" stands inside the plot, at its lower left corner. With `one_minus`, where the
    curve starts there, it stands at the upper left corner. If a line runs through the corner, the key
    moves to the legend.

    To choose the place of the key yourself, write one of these instead of `True`:

    - A position inside the plot: `"top right"`, `"top"`, `"top left"`, `"left"`, `"center"`, `"right"`,
      `"bottom left"`, `"bottom"` or `"bottom right"`.
    - Two numbers for any other place: `(0, 0)` is the lower left corner of the plot, `(1, 1)` the upper
      right one, and `(0.5, 0.9)` is near the top, in the middle.
    - `"legend"`: always in the legend.

    The key stays where you put it, also over a curve, so choose a place without lines.

`legend_numbers`
:   Results in the legend, beside the name of each group.

    - `True`: all available results.
    - `False`: names only.
    - `"events"`: the number of events and subjects.
    - `"median"` or `"hazard ratio"`: this result with its interval.
    - `"p"`: the p-value.
    - A list of these, in the order to show, for example `["median", "hazard ratio"]`.
    - A dictionary with your own headings, for example `{"events": "Deaths / N"}`. The name of the
      result comes first, then your text.

    `"hazard ratio"` and `"p"` require `compare`. For a table, they require `.compare()` and
    `.p_values()`.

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
    change.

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
months = {"ticks": "every 6", "label": "Months"}
compared.plot(x_axis=months)
```

The other methods of the table apply too. This comparison is stratified by the stage:

```python
overall.compare("Chemotherapy", strata="STAGE").plot(x_axis=months)
```

### `x_axis=`: tick marks and range

In `months` above, `"every 6"` puts a mark every 6 months, because the times are months. The numbers at
risk stand at the same marks. This figure has closer marks at the start and ends at 24 months:

```python
overall.plot(x_axis={"ticks": "0, 3, 6 to 24 by 6", "max": 24, "label": "Months"})
```

[Tick marks on an axis](../../guide/figures.md#tick-marks-on-an-axis) shows all ways to write them.

`"max"` only shortens the picture. The median, the hazard ratio and the p-value still use all data, and a
note counts the events that are not shown.

### `y_axis=` and `y_lines=`: the vertical axis

The axis is in percent, from 0 to 100. Write 25 for 25%, not 0.25:

```python
overall.plot(x_axis=months, y_lines={25: "One in four"})
```

### `numbers_below=`: what the numbers count

`"at risk"` is the number of subjects just before this time, so a subject with an event at time 10 is still
counted at 10. `"events"` and `"censored"` are the numbers up to and including this time. The rows
therefore do not always add up to the size of the group. Here, two of five subjects have the time 10, one
of them with the event:

```python
five = pd.DataFrame({"time": [5, 10, 10, 20, 30], "died": [1, 1, 0, 1, 0]})
ts.plot.survival(
    five,
    time="time",
    event={"died": 1},
    numbers_below=["at risk", "events", "censored"],
    x_axis={"ticks": "every 10"},
)
```

### `legend_numbers=`: statistics in the legend

Without a comparison, the legend shows the number of events and the median, the time at which
half of the subjects have had the event:

```python
overall.plot(x_axis=months)
```

A list selects the numbers and their order. Possible values are `"events"`, `"median"`, `"hazard
ratio"` and `"p"`:

```python
compared.plot(legend_numbers=["median", "hazard ratio"], x_axis=months)
```

A string shows a single number:

```python
compared.plot(legend_numbers="p", x_axis=months)
```

`False` shows only the names:

```python
overall.plot(legend_numbers=False, x_axis=months)
```

### `medians=`: remove the median lines

```python
overall.plot(medians=False, x_axis=months)
```

### `censored=`: place the key, or remove the marks

`censored` sets the place of the key, `symbols` its symbol and `texts` its label:

```python
overall.plot(
    censored="top right",
    symbols="plus",
    texts={"Censored": "Lost to follow-up"},
    x_axis=months,
)
```

Two numbers for a place of your own, here at the right and a little below the top:

```python
overall.plot(censored=(1, 0.85), x_axis=months)
```

In the legend:

```python
overall.plot(censored="legend", x_axis=months)
```

Without marks and without a key:

```python
overall.plot(censored=False, x_axis=months)
```

### `symbols=`: choose the censoring marks

A symbol for each group:

```python
overall.plot(symbols={"Chemotherapy": "circle", "New drug": "triangle"}, x_axis=months)
```

With different symbols, a note below the figure explains them, and there is no key.

The same symbol for all groups:

```python
overall.plot(symbols="plus", x_axis=months)
```

### `bands=`: confidence bands

```python
overall.plot(bands=True, x_axis=months)
```

### `bars_at=`: intervals at chosen times

With several groups, vertical bars at a few times are easier to read than bands:

```python
overall.plot(bars_at=[6, 12, 18, 24], censored=False, x_axis=months)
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
    bands=True,
    x_axis=months,
)
```

### `method=`: the interval method

Three methods are available. They differ most in small groups. The default is `"log-log"`, as in
SAS:

```python
few = {"time": "days", "event": {"died": 1}, "where": {"ecog": 2}, "bands": True}
ts.plot.survival(lung, method="log-log", **few)
```

`"log"` is the default of the R package survival:

```python
ts.plot.survival(lung, method="log", **few)
```

`"plain"` is the interval without a transformation:

```python
ts.plot.survival(lung, method="plain", **few)
```

### `one_minus=`: the probability of an event

The curve starts at 0% and rises:

```python
overall.plot(one_minus=True, x_axis=months)
```

### `groups=`: select curves

```python
ts.plot.survival(lung, time="days", event={"died": 1}, by="ecog", groups=["0", "1"])
```

With `compare`, list only the groups to show. The reference group is always included:

```python
ts.plot.survival(
    lung, time="days", event={"died": 1}, by="ecog", compare="0", groups=["2"]
)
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
    y_axis={"label": "Still in treatment (%)"},
)
```

### Errors

A number that requires a comparison:

```{.python .error}
overall.plot(legend_numbers=["median", "hazard ratio"])
```

A table already contains its data. Set these parameters when you create the table:

```{.python .error}
overall.plot(time="AVAL")
```
