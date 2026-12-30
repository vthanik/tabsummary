{{signature}}

## See also

| | |
|---|---|
| [`plot.boxplot`](boxplot.md) | Median, quartiles and outliers |
| [`plot.ecdf`](ecdf.md) | Percent of subjects at or below each value |
| [`plot.qq`](qq.md) | Comparison with a normal distribution |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Counts and distributions](../../guide/figures/counts.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject. If a subject has several rows, select one with
    `where`, for example the row of one visit with `where={"AVISIT": "Week 24"}`. Set `id`, so that
    a second row of a subject raises an error. Without `id`, each row counts as one subject.

`value`
:   Column of numbers or dates, for example `"birth_weight"`. Dates give a [calendar
    axis](../../guide/figures.md#dates-on-an-axis). Missing values are excluded, and a note counts them.

`width`
:   Width of the bars, in the unit of the data: `width=10` places ages 60 to 69 in one bar. A value
    on a boundary belongs to the bar at its right. Default: from the spread and the number of values
    (Freedman-Diaconis rule), rounded to 1, 2 or 5 times a power of ten.

    For dates: `"day"`, `"week"` (from Monday), `"month"`, `"year"`, a number of them such as `"3
    months"`, or a number of days, `width=10`.

`curve`
:   Curve drawn over the bars. Default: none. A group with fewer than 2 different values has no
    curve.

    - `"normal"`: the normal distribution with the same mean and SD.
    - `"kernel"`: a kernel density estimate.

`stats`
:   Height of the bars.

    - `"percent"`: percent of the subjects with a value, for each group.
    - `"n"`: number of subjects.

## Examples

`births` has one row for each of 189 births. `adsl` has one row for each subject of a public
CDISC study.

```python
import pandas as pd
import tabsummary as ts

births = pd.read_csv("data/births.csv")
adsl = pd.read_csv("data/adsl.csv")
```

### One group

Each bar covers an interval of values. Its height is the percent of children in this interval.
`value` is the second parameter, so its name can be left out, as in the next examples.

```python
names = {"birth_weight": "Birth weight (g)"}
ts.plot.histogram(births, value="birth_weight", labels=names)
```

### `by=`: one histogram for each group

All groups have the same intervals and axes, so they are comparable.

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AGE": "Age (years)"},
)
safety.plot.histogram("AGE")
```

### `width=`: the bin width

The width has the unit of the values, so `2` is two years. Narrow bars show more detail, and
wide bars a smoother shape.

```python
safety.plot.histogram("AGE", width=2)
```

```python
safety.plot.histogram("AGE", width=10)
```

With whole numbers and `width=1`, each bar stands on its number, here one for each year of age:

```python
safety.plot.histogram("AGE", width=1)
```

For dates, a bar can be a month, and `"3 months"` is a quarter. The first of a month belongs to the bar that starts there:

```python
screening = pd.read_csv("data/adscreen.csv", parse_dates=["RANDDT"])
ts.plot.histogram(
    screening,
    "RANDDT",
    id="USUBJID",
    width="month",
    stats="n",
    labels={"RANDDT": "Month of randomization"},
)
```

### `curve="normal"`: compare with a normal distribution

The line is a normal distribution with the same mean and SD. If the bars follow it, the values
are approximately normal.

```python
ts.plot.histogram(
    births,
    "birth_weight",
    width=250,
    curve="normal",
    labels={"birth_weight": "Birth weight (g)"},
)
```

### `curve="kernel"`: a smooth density curve

The line is a kernel density estimate, which does not assume a distribution:

```python
ts.plot.histogram(
    births,
    "birth_weight",
    width=250,
    curve="kernel",
    labels={"birth_weight": "Birth weight (g)"},
)
```

### `stats="n"`: counts instead of percents

The default is `"percent"`. `"n"` shows the number of subjects:

```python
safety.plot.histogram("AGE", width=5, stats="n")
```

### `panels=`: one panel for each value

With `by` and `panels`, there is a panel for each combination:

```python
safety.plot.histogram(
    "AGE", width=10, panels="SEX", levels={"SEX": {"Women": "F", "Men": "M"}}
)
```

### `x_axis=`: show a part of the values

Subjects outside the axis have no bar, and a note counts them. They stay in the 100%:

```python
safety.plot.histogram("AGE", width=5, x_axis={"min": 65, "max": 85})
```

### `x_lines=`: a reference line

```python
ts.plot.histogram(
    births,
    "birth_weight",
    width=250,
    x_lines={2500: "Low birth weight"},
    labels={"birth_weight": "Birth weight (g)"},
)
```

### Errors

A column that does not exist. The message suggests the closest name:

```{.python .error}
ts.plot.histogram(births, "birthweight")
```

`width` has the unit of the values. Here, it was given in kilograms, but the data are in grams:

```{.python .error}
ts.plot.histogram(births, "birth_weight", width=0.25)
```
