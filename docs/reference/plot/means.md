{{signature}}

## See also

| | |
|---|---|
| [`over_time`](../over_time.md) | The same numbers as a table |
| [`plot.lines`](lines.md) | One line for each person |
| [`plot.concentration`](concentration.md) | Means of a drug in the blood, on a normal and a log axis |
| [`plot.boxplot`](boxplot.md) | The spread of the values, not only the mean |
| [Values over time](../../guide/figures/over-time.md) | The guide to these figures |

## Parameters

`data`
:   The table with one row for each patient and visit. Often it has several measurements, such as
    systolic and diastolic blood pressure. Then choose one with `where=`, or make a small figure for
    each with `panels=`.

`value`
:   The column with the numbers: the value itself, `"AVAL"`, or the change from baseline, `"CHG"`.
    The figure does not calculate the change. Its label stands at the axis.

`time`
:   The column with the visit.

    - Text, such as `"Week 8"`: the visits stand at equal distances. Put them in order with
      `levels=`.
    - Numbers, such as the week or the day: the distances on the axis are true.

    Use the planned visit and not the real day. With the real day each point would be the mean of
    two or three patients. More than 60 different values stop the figure.

`stats`
:   What the point is, and what the vertical bar through it means. Write the middle first, then the
    bar in brackets.

    - `"mean (ci)"`: the mean and its confidence interval. It shows how exactly the mean is known.
      This is what you get if you leave `stats=` out.
    - `"mean (se)"`: one standard error up and down. It also shows how exactly the mean is known,
      but the bar is only about half as long as a 95% interval.
    - `"mean (sd)"`: one standard deviation up and down. It shows how much the patients differ.
    - `"median (q1, q3)"`: the value in the middle, and the range of the middle half of the
      patients. Good if a few values are very high or very low.
    - `"median (ci)"`: the median and its confidence interval.
    - `"geometric mean (ci)"`: for values above 0 with a few very high ones, such as liver values.
      It is the mean of the logarithms, turned back into the normal unit. A group with a value of 0
      or below at a visit gets no point there, and a note says so.
    - `"mean"`, `"median"` or `"geometric mean"` alone: no bar.

    The bar can also go from the smallest to the largest value, `"median (min, max)"`, or between
    two percentiles, `"median (p10, p90)"`. A note below the figure says what the bar is.

`compare`
:   The name of a group: `compare="Placebo"`. The figure then shows how far each other group is from
    it at each visit, with the confidence interval of this difference. The group itself has no line.

    What is compared depends on `stats=`:

    - A mean: the difference of the two means. The interval comes from a t test that does not need
      the same spread in both groups.
    - A median: the Hodges-Lehmann estimate. It is the median of all differences between a patient
      of one group and a patient of the other.
    - A geometric mean: the ratio of the two. Then 1 means no difference.

    The bar is always a confidence interval, also with `"mean (sd)"`. Each visit is compared alone,
    without baseline or other columns. For an adjusted difference use [`ts.model`](../model.md).

`line`
:   `True` joins the points of a group with a line. `False` draws only the points and their bars,
    for example if the places on the axis are not steps in time.

`apart`
:   Visits that are not a step in time, such as "End of treatment". They stand at the right, behind
    a dotted line, and no line leads to them.

    - One visit: `apart="End of treatment"`.
    - Several: `apart=["End of treatment", "Follow-up"]`.
    - A dictionary gives a new name. Your text stands first, the value in your data second:
      `apart={"Last value": "End of treatment"}`.

    Write the names as `levels=` gives them. At least one visit must stay on the axis.

`confidence`
:   How sure the intervals are, as a number between 0 and 1. `0.9` gives a 90% interval, and its
    bars are shorter. It has an effect only with `(ci)` in `stats=` and with `compare=`.

## Examples

The data are from a public CDISC study. `advs` has the blood pressure of each patient at each visit:
`AVAL` is the value, `CHG` the change from baseline. Baseline is the last visit before the
treatment. `adlb` has laboratory values.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AVISIT": "Visit"},
)
visits = {"AVISIT": ["Baseline", "Week 8", "Week 16", "Week 24"]}
systolic = {"PARAMCD": "SYSBP"}
```

### `value` and `time`: the mean of each group at each visit

The vertical bars are 95% confidence intervals: they show how exactly the mean is known. The numbers
below count the patients. `levels=` puts the visits in their order. Text such as "Week 8" stands at
equal distances:

```python
safety.plot.means(
    advs,
    "AVAL",
    time="AVISIT",
    where=systolic,
    levels=visits,
    labels={"AVAL": "Systolic blood pressure (mmHg)"},
)
```

### Without `ts.subject_data`, and with a number as time

The weight of 50 chicks. `day` is a number, so the distances on the axis are true:

```python
chicks = pd.read_csv("data/chicks.csv")
ts.plot.means(
    chicks,
    "weight",
    time="day",
    id="chick",
    by="diet",
    where={"diet": ["Diet 1", "Diet 3"]},
    labels={"weight": "Weight (g)", "day": "Day"},
)
```

### `stats=`: what the point and its bar mean

The next figures show the change of the blood pressure, so they start at Week 8.

```python
change = {
    "value": "CHG",
    "time": "AVISIT",
    "where": systolic,
    "levels": {"AVISIT": ["Week 8", "Week 16", "Week 24"]},
    "labels": {"CHG": "Change of the blood pressure (mmHg)"},
}
```

`"mean (se)"`: the standard error is another way to say how exactly the mean is known.

```python
safety.plot.means(advs, **change, stats="mean (se)")
```

`"mean (sd)"`: the standard deviation says how much the patients differ from each other.

```python
safety.plot.means(advs, **change, stats="mean (sd)")
```

`"median (q1, q3)"`: the median is the value in the middle. About half of the patients lie inside
the bar.

```python
safety.plot.means(advs, **change, stats="median (q1, q3)")
```

`"median (ci)"`: the median with its confidence interval.

```python
safety.plot.means(advs, **change, stats="median (ci)")
```

`"mean"`: no bars.

```python
safety.plot.means(advs, **change, stats="mean")
```

`"geometric mean (ci)"` is for values above 0 with a few very high ones, such as liver values:

```python
safety.plot.means(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "ALT"},
    levels=visits,
    stats="geometric mean (ci)",
    labels={"AVAL": "ALT (U/L)"},
)
```

### `confidence=`: 90% instead of 95%

```python
safety.plot.means(advs, **change, confidence=0.9)
```

### `compare=`: the difference to a group

The figure shows how far each dose is from placebo. If the bar crosses 0, the study does not show a
difference at this visit.

```python
safety.plot.means(advs, **change, compare="Placebo")
```

`stats=` decides what is compared. With a geometric mean it is a ratio, and 1 means no difference:

```python
safety.plot.means(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "ALT"},
    levels=visits,
    stats="geometric mean (ci)",
    compare="Placebo",
    labels={"AVAL": "ALT"},
)
```

### `line=`: only the points

`False` leaves the line out:

```python
safety.plot.means(advs, **change, line=False)
```

### `apart=`: a visit that stands alone

"End of treatment" is the last value of each patient, whenever that was. It is not a step after
Week 24, so it stands behind a line:

```python
last = advs[advs["AVISIT"] != "Baseline"].sort_values("AVISITN")
last = last.groupby(["USUBJID", "PARAMCD"], as_index=False).last()
with_end = pd.concat([advs, last.assign(AVISIT="End of treatment")])
order = {"AVISIT": ["Week 8", "Week 16", "Week 24", "End of treatment"]}
safety.plot.means(
    with_end,
    "CHG",
    time="AVISIT",
    where=systolic,
    levels=order,
    apart="End of treatment",
    labels={"CHG": "Change of the blood pressure (mmHg)"},
)
```

A list names several visits. A dictionary gives a new name:

```python
safety.plot.means(
    with_end,
    "CHG",
    time="AVISIT",
    where=systolic,
    levels=order,
    apart={"Last value": "End of treatment"},
    labels={"CHG": "Change of the blood pressure (mmHg)"},
)
```

### `numbers_below=`: rows of numbers under the axis

Without it, the number of patients stands there. A list gives several rows:

```python
safety.plot.means(advs, **change, numbers_below=["n", "mean (sd)"])
```

`False` hides them:

```python
safety.plot.means(advs, **change, numbers_below=False)
```

### `panels=`: a small figure for each measurement

```python
safety.plot.means(
    advs,
    "CHG",
    time="AVISIT",
    levels={
        "AVISIT": ["Week 8", "Week 16", "Week 24"],
        "PARAMCD": {"Systolic (mmHg)": "SYSBP", "Pulse (beats/min)": "PULSE"},
    },
    panels="PARAMCD",
    labels={"CHG": "Change from baseline"},
)
```

### `total=` and `pool=`: more groups

`total=` adds a line for everybody, `pool=` one for joined groups:

```python
safety.plot.means(
    advs, **change, pool={"Any dose": ["Low Dose", "High Dose"]}, total="All patients"
)
```

### `line_types=`, `symbols=` and `colors=`: how the groups look

Write a dictionary for some groups, or one word for all. `line_types=` knows `"solid"`, `"dashed"`,
`"dotted"`, `"dash-dot"` and `"long dash"`:

```python
safety.plot.means(
    advs,
    **change,
    line_types={"Placebo": "dotted", "Low Dose": "dashed", "High Dose": "solid"},
    symbols="circle",
    colors={"Placebo": "#8A8F98", "Low Dose": "#86AEDD", "High Dose": "#1D4E9E"},
)
```

### `x_axis=`, `y_axis=`, `x_lines=`, `y_lines=`

```python
ts.plot.means(
    chicks,
    "weight",
    time="day",
    id="chick",
    x_axis={"label": "Day of life", "ticks": "every 7"},
    y_axis={"label": "Weight (g)", "min": 0, "max": 250},
    x_lines={14: "Two weeks"},
    y_lines={200: "Goal"},
)
```

[All words that figures share](index.md#words-of-all-figures)

### When something is wrong

Without `where=` each patient has three values at a visit: systolic, diastolic and pulse. The
message says what to do:

```{.python .error}
safety.plot.means(advs, "CHG", time="AVISIT")
```

A bar that `stats=` does not know:

```{.python .error}
safety.plot.means(advs, **change, stats="median (sd)")
```
