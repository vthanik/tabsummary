{{signature}}

## See also

| | |
|---|---|
| [`survival`](../survival.md) | The same numbers as a table |
| [`plot.cumulative_incidence`](cumulative_incidence.md) | When another event can come first |
| [`plot.forest`](forest.md) | The hazard ratio in groups of patients |
| [Words of all figures](index.md#examples) | Colors, line types, axes, small figures, with a picture of each |
| [How long until it happened?](../../guide/figures/time-to-event.md) | The guide to it |

## Parameters

`data`
:   Your table, from pandas or Polars, with one row for each patient. It can also be a table that
    you made with [`ts.survival`](../survival.md). Then the figure shows the same numbers as the
    table, and `overall.plot()` is a shorter way to write it.

    A table of `ts.survival` knows its data already. Say `time=`, `event=`, `by=`, `where=`,
    `time_unit=`, `method=` and `confidence=` when you make the table, not in the figure.

`time`
:   The column with the time until the event. For a patient without the event it is the time until
    the patient was last seen.

    - A name: `time="days"`. The label of the column stands under the axis.
    - A dictionary with your own text: `time={"days": "Days since the start"}`.

    A patient with an empty time is left out, and a note below the figure counts them.

`event`
:   Which patients had the event. The column stands first, then the value that means "it happened":
    `event={"died": 1}`.

    - Several values: `event={"DCSREAS": ["Death", "Lack of efficacy"]}`. One of them is enough.
    - In the ADaM standard the column `CNSR` counts the other way round. 0 means that it happened,
      so write `event={"CNSR": 0}`.

    All other patients are censored: they had no event as long as they were seen. If you mix up the
    two values, the curve is wrong and no message comes. Compare the number of events with your
    data.

`empty`
:   What an empty cell in the column of `event=` means. `empty="no"` says that the event did not
    happen, for example an empty reason for stopping. If you do not write it, patients with an empty
    cell are left out, and a note counts them.

`compare`
:   The group that the others are compared with. The legend then has two more columns: the hazard
    ratio with its interval, and the p value of the log-rank test.

    - The name of a group: `compare="Chemotherapy"`. It must be one of the values of `by=`.
    - `True`: the first group.

    A hazard ratio of 0.5 means that the event comes half as often, at any time, as in the group
    that you name. The figure needs `by=`. For a table use [`.compare()`](../compare.md) before
    `.plot()`. There you can also adjust for other columns.

`groups`
:   Draws only some curves, in a list: `groups=["0", "1"]`. If you leave it out, all groups are
    drawn. The curves that stay do not change. With `compare=`, the group to compare with is always
    drawn: `compare="0", groups=["2"]` shows two curves.

`bands`
:   `True` draws the interval around each curve as a light area. It shows how sure the curve is, and
    it gets wider at the right, where few patients are left. `False` is what you get. With more than
    two or three groups the areas cover each other. A curve that ends at 0% has no interval at this
    last point, so the area goes on with the limits of the step before, as in R.

`medians`
:   A dotted line shows the median: the time when half of the patients had the event. `False` leaves
    the lines out. A curve that stays above 50% has no median, and so no line.

`censored`
:   A small mark on the curve shows each patient who was last seen without the event. `False` leaves
    the marks out. Choose another mark with `symbols=`.

`legend_numbers`
:   What stands beside the name of each group in the legend.

    - `True`: everything that is known.
    - A list, in your order: `legend_numbers=["median", "hazard ratio"]`. The words are `"events"`
      (how many had the event, and how many patients there are), `"median"` with its interval,
      `"hazard ratio"` with its interval, and `"p"`.
    - One word: `legend_numbers="median"`.
    - `False`: only the names.

    `"hazard ratio"` and `"p"` need `compare=`. If you start from a table, `"hazard ratio"` needs
    `.compare()`, and `"p"` also needs `.p_values()`.

`one_minus`
:   `True` turns the curve round. It shows the share with the event, starts at 0% and rises. This is
    easier to read if the event is rare. If patients can have another event first, use
    [`ts.plot.cumulative_incidence`](cumulative_incidence.md), because this curve would be too high.

`time_unit`
:   The unit of the time in your data: `"days"`, `"weeks"`, `"months"` or `"years"`. It gives the
    axis its name and marks at round places, such as every 6 months. If you leave it out, the name
    of the column stands under the axis.

`show_in`
:   Another unit for the axis, with the same words. `time_unit="days", show_in="months"` divides
    your days by 30.4375, the mean length of a month. The median in the legend changes too. It needs
    `time_unit=`.

`method`
:   How the interval around the curve and the median is made. The curve itself does not change.

    - `"log-log"`: what SAS takes, and what you get. It never leaves 0% to 100%, and it works well
      with few patients.
    - `"log"`: what R takes. Its upper end can be above 100% and is then cut.
    - `"plain"`: the curve plus and minus 1.96 standard errors. It is in many textbooks, but near 0%
      and 100% it is not good.

    Take the one that your study plan names.

`confidence`
:   How sure the intervals are, as a number between 0 and 1. `0.90` gives 90% intervals for the
    band, the median and the hazard ratio.

## Examples

`lung` has 228 patients with advanced lung cancer, one row for each. `adsl` and `adtte` come from a
cancer trial with two treatments. Its patients are made up.

```python
import pandas as pd
import tabular_summary as ts

lung = pd.read_csv("data/lung.csv")
adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
```

### `time=` and `event=`: one curve

`time=` is the column with the time. `event=` says which value means that it happened. All other
patients were still alive when they were last seen. They are called censored, and a small mark on
the curve shows each of them:

```python
ts.plot.survival(lung, time="days", event={"died": 1})
```

### `by=`: one curve for each group

```python
ts.plot.survival(lung, time="days", event={"died": 1}, by="sex")
```

### `compare=`: the hazard ratio and the p value

Name the group to compare with. The hazard ratio says how fast people die in one group, divided by
the other group. The p value is from the log-rank test:

```python
ts.plot.survival(lung, time="days", event={"died": 1}, by="sex", compare="Men")
```

### `time_unit=` and `show_in=`: days in the data, months on the axis

```python
ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", time_unit="days", show_in="months"
)
```

`"weeks"` works too:

```python
ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", time_unit="days", show_in="weeks"
)
```

### In a trial: the patients once, then the figure

`ts.subject_data` knows the patients and their treatment. `where=` chooses the rows of `adtte`:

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

A table of `ts.survival` draws itself. Table and figure then have the same numbers. `.p_values()`
adds the p value to both:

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

The steps of the table work here too. This one compares inside each stage and puts the results
together:

```python
overall.compare("Chemotherapy", strata="STAGE").plot(x_axis=months)
```

### `legend_numbers=`: what stands beside the names

Without a comparison there are the events and the median, the time when half of the patients had the
event:

```python
overall.plot(x_axis=months)
```

Choose the numbers and their order. The words are `"events"`, `"median"`, `"hazard ratio"` and
`"p"`:

```python
compared.plot(legend_numbers=["median", "hazard ratio"], x_axis=months)
```

One word is enough for one number:

```python
compared.plot(legend_numbers="p", x_axis=months)
```

`False` leaves only the names:

```python
overall.plot(legend_numbers=False, x_axis=months)
```

### `medians=`: without the dotted lines

```python
overall.plot(medians=False, x_axis=months)
```

### `censored=`: without the marks on the curves

```python
overall.plot(censored=False, x_axis=months)
```

### `symbols=`: other marks for the censored patients

One symbol for each group:

```python
overall.plot(symbols={"Chemotherapy": "circle", "New drug": "triangle"}, x_axis=months)
```

The same symbol for all:

```python
overall.plot(symbols="plus", x_axis=months)
```

### `bands=`: the interval around each curve

```python
overall.plot(bands=True, x_axis=months)
```

### `confidence=`: another width of the interval

It changes the bands and the interval of the median:

```python
efficacy.plot.survival(
    adtte,
    time="AVAL",
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
    confidence=0.90,
    bands=True,
    x_axis=months,
)
```

### `method=`: how the interval is made

Three methods are in use. They differ most when there are few patients. `"log-log"` is the one that
you get:

```python
few = {"time": "days", "event": {"died": 1}, "where": {"ecog": 2}, "bands": True}
ts.plot.survival(lung, method="log-log", **few)
```

`"log"` is the one that R takes:

```python
ts.plot.survival(lung, method="log", **few)
```

`"plain"` is the simple one from the textbooks:

```python
ts.plot.survival(lung, method="plain", **few)
```

### `one_minus=`: the share with the event

The curve starts at 0% and rises:

```python
overall.plot(one_minus=True, x_axis=months)
```

### `groups=`: only some of the curves

```python
ts.plot.survival(lung, time="days", event={"died": 1}, by="ecog", groups=["0", "1"])
```

With `compare=` name only the groups that you want to see. The group that they are compared with is
drawn too:

```python
ts.plot.survival(
    lung, time="days", event={"died": 1}, by="ecog", compare="0", groups=["2"]
)
```

### `empty=`: an empty cell means that it did not happen

In this trial `DCSREAS` is the reason why a patient stopped. It is empty for those who finished.
`empty="no"` says that these cells are right, and not missing:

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

### When something is wrong

A number that needs a comparison says so:

```{.python .error}
overall.plot(legend_numbers=["median", "hazard ratio"])
```

A table knows its data already. Say these words when you make the table:

```{.python .error}
overall.plot(time="AVAL")
```
