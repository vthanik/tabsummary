{{signature}}

## See also

| | |
|---|---|
| [`plot.scatter`](scatter.md) | Two numeric variables against each other, with the correlation |
| [`stat.bland_altman`](../stat/correlation-and-agreement.md#bland_altman) | The mean difference and the limits as numbers |
| [Change a figure](../figure.md) | Legend, axes, colors, texts and size: a method for each part |
| [Relationship between two variables](../../guide/figures/two-numbers.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with one row for each subject and one variable for each method. If your data have one row for
    each method, [reshape them first](#one-row-for-each-method).

`first`
:   Variable of the first method, usually the new one. The figure shows `first` minus `second`, so a point
    above 0 means that the first method measured more.

`second`
:   Variable of the second method, usually the reference, in the same unit. Rows without `first` or `second`
    are excluded, and a note counts them.

`percent`
:   If `True`, shows each difference as a percent of the mean of the pair. Use it if the differences grow
    with the size of the values. The values must be positive: a negative mean is an error. Pairs with a mean
    of 0 are excluded, and a note counts them.

`by`
:   Variable with the groups, for example `by="SEX"`. Each group has its own color and symbol. The lines are
    calculated from all subjects together. For separate lines, use `panels`.

`id`
:   Variable that identifies the subject. The variable `subject` of `plot.numbers` then says whose point it is.
    If a subject has several rows, a note says that the intervals are too narrow.

`confidence`
:   Confidence level of the bands, between 0 and 1. It does not affect the limits of agreement, which are
    always the mean difference plus and minus 1.96 SD. Default: 0.95.

## Examples

`pressure` has the blood pressure of 15 subjects, measured on the arm and with a new device on the wrist. The
values are simulated. There is one row for each subject and one variable for each device.

```python
import pandas as pd
import tabsummary as ts

pressure = pd.DataFrame(
    {
        "person": range(1, 16),
        "sex": ["Women"] * 8 + ["Men"] * 7,
        "arm": [118, 125, 131, 142, 99, 156, 138, 122, 147, 133, 128, 115, 161, 139, 120],
        "wrist": [121, 122, 137, 145, 98, 165, 141, 121, 155, 134, 133, 113, 169, 146, 119],
    }
)
names = {"wrist": "Wrist (mmHg)", "arm": "Arm (mmHg)", "sex": "Sex"}
```

### `first=` and `second=`: two methods

Each point is a subject. Its height is `first` minus `second`. These are the second and third parameters, so
their names can be left out, as in the next examples:

```python
devices = ts.plot.bland_altman(pressure, first="wrist", second="arm", labels=names)
devices
```

The solid line is the mean difference. The dashed lines are the limits of agreement, which contain about 95%
of the differences. The bands are the confidence intervals of the three lines. Whether such differences are
acceptable is a clinical decision.

If both labels end with the same unit in parentheses, each axis names it once.

### `.add_stats()`: more results below the plot

Possible names are `"n"`, `"mean difference"`, `"lower limit"`, `"upper limit"` and `"sd"`, the standard
deviation of the differences:

```python
devices.add_stats("mean difference", "sd")
```

`plot.results` has all of them, not rounded:

```python
devices.results
```

### `percent=`: differences in percent

`pk` has the exposure to a drug (AUC) of 48 subjects, up to the last sample and extrapolated to infinity.
The larger the exposure, the larger the difference between the two:

```python
pk = pd.read_csv("data/pk_dose.csv")
exposure = {"AUCINF": "AUC to infinity (h*ng/mL)", "AUCT": "AUC to last sample (h*ng/mL)"}
ts.plot.bland_altman(pk, "AUCINF", "AUCT", labels=exposure)
```

As a percent of the mean, the difference no longer depends on the size of the exposure. A
[log axis](../figure/axes-and-grid.md#x_axis) spreads out the low values:

```python
ts.plot.bland_altman(pk, "AUCINF", "AUCT", percent=True, labels=exposure).x_axis(
    scale="log"
)
```

### `by=`: groups with their own symbols

The lines still refer to all subjects together:

```python
ts.plot.bland_altman(pressure, "wrist", "arm", by="sex", labels=names)
```

### `panels=`: lines for each group

```python
ts.plot.bland_altman(pressure, "wrist", "arm", panels="sex", labels=names)
```

### `.add_refline()`: the largest acceptable difference

Define it before you look at the data:

```python
devices.add_refline(y=15, label="Largest allowed").add_refline(y=-15)
```

### `.add_points()`: highlight some subjects

Calculate their place first. Here the squares are the subjects with 150 mmHg or more on the arm:

```python
high = pressure[pressure["arm"] >= 150]
high = high.assign(
    mean=(high["wrist"] + high["arm"]) / 2, difference=high["wrist"] - high["arm"]
)
devices.add_points(
    high,
    x="mean",
    y="difference",
    label="150 mmHg or more on the arm",
    marker="square",
    color="firebrick",
)
```

### `.points()`, `.lines()` and `.bands()`: the look

```python
devices.points(marker="open circle", color="black").lines(color="firebrick").bands(
    color="firebrick", alpha=0.08
)
```

Lines without their bands:

```python
devices.bands(visible=False)
```

### `.x_axis()` and `.y_axis()`: your own labels

```python
devices.x_axis(label="Mean of both devices (mmHg)").y_axis(
    label="Difference (mmHg)", limits=(-20, 20)
)
```

### `confidence=`: the confidence level

The level applies to the bands. The limits of agreement always contain about 95% of the differences.

```python
ts.plot.bland_altman(pressure, "wrist", "arm", confidence=0.9, labels=names)
```

### `id`: the variable that identifies the subject

`plot.numbers` has the values of each point. With `id`, its column `subject` says whose point it is:

```python
known = ts.plot.bland_altman(pressure, "wrist", "arm", id="person", labels=names)
known.numbers.head()
```

### One row for each method

`advs` has one row for each subject and visit. `pivot` makes a variable for each visit. The figure then shows how
much the pulse of a subject differs between two visits:

```python
advs = pd.read_csv("data/advs.csv")
pulse = advs[advs["PARAMCD"] == "PULSE"]
wide = pulse.pivot(index="USUBJID", columns="AVISIT", values="AVAL").reset_index()
ts.plot.bland_altman(wide, "Week 8", "Baseline").x_axis(
    label="Mean of both visits (beats/min)"
).y_axis(label="Week 8 minus baseline (beats/min)")
```

### Errors

A figure of agreement compares two variables:

```{.python .error}
ts.plot.bland_altman(pressure, "wrist")
```

A variable that does not exist:

```{.python .error}
ts.plot.bland_altman(pressure, "wrist", "arms")
```

A difference can be negative, so it has no logarithm:

```{.python .error}
devices.y_axis(scale="log")
```
