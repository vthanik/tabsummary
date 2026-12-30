{{signature}}

## See also

| | |
|---|---|
| [`over_time`](../over_time.md) | Statistics at each visit |
| [`plot.lines`](lines.md) | One line for each subject |
| [`plot.concentration`](concentration.md) | Mean drug concentration, on a linear and a log scale |
| [`plot.boxplot`](boxplot.md) | Median, quartiles and outliers |
| [Values over time](../../guide/figures/over-time.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject and visit. If it contains several measurements, such as
    systolic and diastolic blood pressure, select one with `where`, or use `panels` for one panel
    each.

`value`
:   Numeric column with the measured value, for example `"AVAL"`, or with the change from baseline, for
    example `"CHG"`. The change is not calculated for you. The label of the column is shown at the
    axis.

`time`
:   Column with the planned visit. Do not use the actual day, because each point would then be the
    mean of very few subjects. More than 60 different values raise an error.

    - Names with a time, such as `"Baseline"` and `"Week 8"`: drawn to scale, in the order of
      `levels`. If a visit in the middle has no time, all visits are equally spaced.
    - Other names, such as `"Visit 2"`: equally spaced.
    - Numbers, such as the week: drawn to scale.
    - Dates: drawn to scale on a [calendar axis](../../guide/figures.md#dates-on-an-axis).

    `x_axis={"scale": "steps"}` spaces all visits equally.
    [Order and distance of the visits](#time-the-order-and-the-distance-of-the-visits).

`stats`
:   Estimate and error bar, written as the estimate followed by the bar in parentheses. A note names
    the bar.

    - `"mean (ci)"`: mean and confidence interval.
    - `"mean (se)"`: mean and standard error.
    - `"mean (sd)"`: mean and standard deviation, the spread of the values. Also `"mean (min, max)"` and
      `"mean (q1, q3)"`.
    - `"median (q1, q3)"`: median and quartiles. Also `"median (min, max)"`, or percentiles,
      `"median (p10, p90)"`.
    - `"median (ci)"`: median and confidence interval.
    - `"geometric mean (ci)"`: for positive, skewed values such as liver enzymes. A group with a
      value of 0 or below has no point at that visit, and a note says so. With `"geometric mean
      (geometric sd)"`, the bar is the mean divided and multiplied by the geometric SD.
    - `"mean"`, `"median"` or `"geometric mean"`: no error bar.

    The bar is one standard error or one standard deviation long in each direction. A multiple, such as
    2 SE, is not possible. In large groups, `"mean (ci)"` is close to it.

`compare`
:   Reference group, for example `compare="Placebo"`. The figure then shows the comparison of each other
    group with it at each visit, always with a confidence interval. The measure depends on `stats`:

    - Mean: difference of the means, with an interval from Welch's t test.
    - Median: Hodges-Lehmann estimate of the difference.
    - Geometric mean: ratio of the geometric means.

    A group of `total` or `pool` that shares subjects with the reference group is not drawn, and a note
    says so.

    Each visit is analyzed separately and without covariates. For adjusted differences, use
    [`ts.model`](../model.md).

`line`
:   If `True`, connects the points of a group. `False` draws only points and error bars, for example
    if the categories are not times.

`offset`
:   If `True`, the groups stand slightly beside each other, so that their error bars can be seen. A
    note says so. `False` draws all groups exactly at the visit. Without error bars, they always stand
    there. With `subjects=True`, they always stand beside each other.

`bars`
:   Direction of the error bars. `"both"` is the default, `"up"` draws only the upper half.

`subjects`
:   If `True`, also draws the value of each subject as an open symbol, with the mean and its error bar
    beside them. Not available with `compare`.

`apart`
:   Visits that are not a point in time, such as the last value of each subject. They are placed at
    the right, separated by a line, and not connected to the other visits. At least one visit must
    remain on the axis.

    - One visit, for example `apart="End of treatment"`, or a list of visits.
    - A dictionary to rename a visit, for example `apart={"Last value": "End of treatment"}`. The new
      name comes first.

    Use the names as set in `levels`.

`confidence`
:   Confidence level, between 0 and 1: `confidence=0.90` gives 90% intervals. It applies to `(ci)`
    in `stats` and to `compare`.

## Examples

The data come from a public CDISC study, except the ECG data, which are simulated. Each has one row for each
subject, test and visit: `advs` the vital signs, `adlb` five laboratory tests, `adeg` the QTcF interval of
the ECG, and `adqs` a cognitive score. `AVAL` is the value, `CHG` the change from baseline, and `PARAM` the
name of the test.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
adlb = pd.read_csv("data/adlb.csv")
adeg = pd.read_csv("data/adeg.csv")
adqs = pd.read_csv("data/adqs.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AVISIT": "Visit"},
)
visits = {"AVISIT": ["Baseline", "Week 8", "Week 16", "Week 24"]}
```

### `value` and `time`: the mean at each visit

`panels` names the column with the tests, so each test gets a panel. The vertical bars are 95% confidence
intervals of the means. The numbers below are the numbers of subjects. `levels` sets the order of the visits.
Names such as `Week 8` contain a time, so the visits are drawn to scale:

```python
safety.plot.means(
    advs, "AVAL", time="AVISIT", panels="PARAM", levels=visits, labels={"AVAL": "Value"}
)
```

A single test, selected with `where`:

```python
safety.plot.means(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "K"},
    levels=visits,
    labels={"AVAL": "Potassium (mmol/L)"},
)
```

If the data hold only one test, neither `panels` nor `where` is needed:

```python
safety.plot.means(
    adqs, "AVAL", time="AVISIT", levels=visits, labels={"AVAL": "ADAS-Cog (11)"}
)
```

### `time=`: the order and the distance of the visits

The order comes from `levels`. Without `levels`, it is the order stored in the column, then the order of a
numeric column with the same name and an N, such as `AVISITN` for `AVISIT`, then the alphabet, with
Week 2 before Week 10 ([details](../../guide/order.md)).

A name has a time if it contains a number and a unit. The figure reads the positions from the names:

| Visits, in this order | Positions |
|---|---|
| `Baseline`, `Week 8`, `Week 24` | 0, 8, 24 |
| `Predose`, `0.5 h`, `1 h`, `4 h` | 0, 0.5, 1, 4 |
| `Day 1`, `Day 8`, `Day 15` | 1, 8, 15 |
| `Baseline`, `Day 15`, `Week 4`, `Month 3` | 0, 15, 28, 91.3. Several units: the smallest one counts, here days |
| `Screening`, `Baseline`, `Week 4`, `Week 12` | -4, 0, 4, 12. A first or last visit without a time stands one step before or after the others, and a note says so |
| `Baseline`, `Week 4`, `Unscheduled`, `Week 8` | 0, 1, 2, 3. A visit in the middle has no time, so all distances are equal |
| `Week 8`, `Week 4`, `Baseline` | 0, 1, 2. The times do not go up |
| `Visit 1`, `Visit 2`, `Visit 9` | 0, 1, 2. No unit |

The numbers in `x_lines`, `"min"` and `"max"` are these positions. Here, 12 is week 12, between two visits:

```python
safety.plot.means(
    advs,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    x_lines={12: "Interim analysis"},
    labels={"AVAL": "Systolic blood pressure (mmHg)"},
)
```

To keep the scale although one visit has no time, move this visit to the right with `apart`:

```python
unplanned = advs.assign(AVISIT=advs["AVISIT"].replace({"Week 16": "Unscheduled"}))
safety.plot.means(
    unplanned,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    apart="Unscheduled",
    labels={"AVAL": "Systolic blood pressure (mmHg)"},
)
```

### Without `ts.subject_data`, and with a number as time

The weights of 50 chicks. `day` is a number, so the axis is a true time scale:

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

### `stats=`: choose estimate and error bar

The next figures show the change of the QTcF interval, so they start at week 8.

```python
change = {
    "value": "CHG",
    "time": "AVISIT",
    "levels": {"AVISIT": ["Week 8", "Week 16", "Week 24"]},
    "labels": {"CHG": "Change in QTcF (ms)"},
}
```

`"mean (se)"`: the standard error measures the precision of the mean.

```python
safety.plot.means(adeg, **change, stats="mean (se)")
```

`"mean (sd)"`: the standard deviation measures the variation between subjects.

```python
safety.plot.means(adeg, **change, stats="mean (sd)")
```

`"median (q1, q3)"`: the bar contains the middle half of the subjects.

```python
safety.plot.means(adeg, **change, stats="median (q1, q3)")
```

`"median (ci)"`: the median with its confidence interval.

```python
safety.plot.means(adeg, **change, stats="median (ci)")
```

`"mean (min, max)"`: the bar ends at the smallest and the largest value.

```python
safety.plot.means(adeg, **change, stats="mean (min, max)")
```

`"mean"`: no bars.

```python
safety.plot.means(adeg, **change, stats="mean")
```

`"geometric mean (ci)"` suits skewed positive values such as liver enzymes:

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

### `confidence=`: the confidence level

```python
safety.plot.means(adeg, **change, confidence=0.9)
```

### `compare=`: the difference from a reference group

The figure shows the difference between each dose and placebo. If the bar includes 0, the
difference at this visit is not significant:

```python
safety.plot.means(
    advs,
    "CHG",
    time="AVISIT",
    panels="PARAM",
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
    compare="Placebo",
    labels={"CHG": "Change from baseline"},
)
```

`stats` determines the measure. For a geometric mean, it is a ratio, and 1 means no difference:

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

### `line=`: points without lines

`False` omits the line:

```python
safety.plot.means(adeg, **change, line=False)
```

### `offset=`: groups exactly at the visit

`False` draws all groups at the same place, so that the error bars can cover each other:

```python
safety.plot.means(adeg, **change, offset=False)
```

### `bars="up"`: only the upper half of the error bars

```python
safety.plot.means(adeg, **change, stats="mean (sd)", bars="up")
```

### `subjects=True`: the values of the subjects beside the mean

Use this for few subjects, for example to show the area under the curve in a study of single doses.
`time` can be any column, also the dose. In `teeth`, 60 guinea pigs received one of three doses of
vitamin C:

```python
teeth = pd.read_csv("data/teeth.csv")
ts.plot.means(
    teeth,
    "length",
    time="dose",
    id="animal",
    by="given_as",
    stats="geometric mean (ci)",
    subjects=True,
    line=False,
    x_axis={"scale": "steps"},
    labels={"dose": "Dose (mg a day)", "length": "Length of the tooth cells"},
)
```

### `apart=`: separate a visit

This example adds a visit with the name `End of treatment`: the last value of each subject at any
visit. It does not follow week 24 in time, so it is separated by a line:

```python
last = adeg[adeg["AVISIT"] != "Baseline"].sort_values("AVISITN")
last = last.groupby("USUBJID", as_index=False).last()
with_end = pd.concat([adeg, last.assign(AVISIT="End of treatment")])
order = {"AVISIT": ["Week 8", "Week 16", "Week 24", "End of treatment"]}
safety.plot.means(
    with_end,
    "CHG",
    time="AVISIT",
    levels=order,
    apart="End of treatment",
    labels={"CHG": "Change in QTcF (ms)"},
)
```

A list separates several visits. A dictionary also sets a new name:

```python
safety.plot.means(
    with_end,
    "CHG",
    time="AVISIT",
    levels=order,
    apart={"Last value": "End of treatment"},
    labels={"CHG": "Change in QTcF (ms)"},
)
```

### `numbers_below=`: numbers below the axis

By default, the number of subjects is shown. A list shows several rows:

```python
safety.plot.means(adeg, **change, numbers_below=["n", "mean (sd)"])
```

`False` omits the numbers:

```python
safety.plot.means(adeg, **change, numbers_below=False)
```

### `panels=`: one panel for each measurement

Every test of the data has a panel. The scale of the value axis differs between them:

```python
safety.plot.means(
    adlb, "AVAL", time="AVISIT", panels="PARAM", levels=visits, labels={"AVAL": "Value"}
)
```

`levels` selects some of the tests, sets their order and gives them shorter names:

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

### `total=` and `pool=`: add groups

`total` adds a line for all subjects, and `pool` a line for combined groups:

```python
safety.plot.means(
    adqs,
    "AVAL",
    time="AVISIT",
    levels=visits,
    pool={"Any dose": ["Low Dose", "High Dose"]},
    total="All patients",
    labels={"AVAL": "ADAS-Cog (11)"},
)
```

### `line_types=`, `symbols=` and `colors=`: the style of the groups

A dictionary applies to some groups, a string to all. The values of `line_types` are `"solid"`,
`"dashed"`, `"dotted"`, `"dash-dot"` and `"long dash"`:

```python
safety.plot.means(
    adeg,
    **change,
    line_types={"Placebo": "dotted", "Low Dose": "dashed", "High Dose": "solid"},
    symbols="circle",
    colors={"Placebo": "#8A8F98", "Low Dose": "#86AEDD", "High Dose": "#1D4E9E"},
)
```

### `x_axis={"scale": "steps"}`: visits at equal distances

By default, the distance between two visits corresponds to the time between them. `"steps"` puts all
visits at the same distance from each other. Here, the times between them are 8 and 16 weeks:

```python
safety.plot.means(
    advs,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "PULSE"},
    levels={"AVISIT": ["Baseline", "Week 8", "Week 24"]},
    labels={"AVAL": "Pulse rate (beats/min)"},
    x_axis={"scale": "steps"},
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

[Shared parameters of all figures](index.md#shared-parameters)

### Errors

Without `panels` or `where`, each subject has three values at a visit: systolic, diastolic and pulse. The
message shows the ways out:

```{.python .error}
safety.plot.means(advs, "CHG", time="AVISIT")
```

A statistic that this figure does not support:

```{.python .error}
safety.plot.means(adeg, **change, stats="median (sd)")
```
