{{signature}}

## See also

| | |
|---|---|
| [`plot.scatter`](scatter.md) | Two numeric columns against each other |
| [`plot.roc`](roc.md) | ROC curve of a score |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Relationship between two variables](../../guide/figures/two-numbers.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject and one column for each method. If your data have one
    row for each method, reshape them first, for example with `data.pivot(...)` in pandas. If a
    subject has several rows, a note says that the intervals are too narrow.

`first`
:   Column of the first method, usually the new one. The figure shows `first` minus `second`, so a
    point above 0 means that the first method measured more.

`second`
:   Column of the second method, usually the reference, in the same unit.

`percent`
:   If `True`, shows each difference as a percent of the mean of the pair. Use it if the differences
    grow with the size of the values. Values must be positive: a mean of 0 excludes the pair, with a
    note, and a negative mean raises an error.

`confidence`
:   Confidence level of the bands around the lines, between 0 and 1. It does not affect the limits
    of agreement, which are always the mean difference plus and minus 1.96 SD.

## Examples

The data contain the blood pressure of 15 subjects, measured on the arm and with a new device on
the wrist. They are simulated. There is one row for each subject and one column for each device.

```python
import pandas as pd
import tabular_summary as ts

pressure = pd.DataFrame({
    "person": range(1, 16),
    "sex": ["Women"] * 8 + ["Men"] * 7,
    "arm": [118, 125, 131, 142, 99, 156, 138, 122, 147, 133, 128, 115, 161, 139, 120],
    "wrist": [121, 122, 137, 145, 98, 165, 141, 121, 155, 134, 133, 113, 169, 146, 119],
})
names = {"wrist": "Wrist", "arm": "Arm", "sex": "Sex"}
```

### Two methods

Each point is a subject. Its height is `first` minus `second`. These are the second and third
parameters, so their names can be left out, as in the next examples. The middle line is the mean
difference. The outer lines are the limits of agreement, which contain about 95% of the
differences. The bands are the confidence intervals of the lines. Whether the differences are
acceptable is a clinical decision.

```python
ts.plot.bland_altman(pressure, first="wrist", second="arm", labels=names)
```

### `x_axis=` and `y_axis=`: label the axes

```python
ts.plot.bland_altman(
    pressure,
    "wrist",
    "arm",
    x_axis={"label": "Mean of both devices (mmHg)"},
    y_axis={"label": "Wrist minus arm (mmHg)"},
)
```

### `percent=True`: differences in percent

Differences often increase with the size of the value. In this case, the difference in percent
is more informative than the difference in mmHg.

```python
ts.plot.bland_altman(pressure, "wrist", "arm", percent=True, labels=names)
```

### `confidence=`: the confidence level

The level applies to the bands. The limits of agreement always contain about 95% of the
differences.

```python
ts.plot.bland_altman(pressure, "wrist", "arm", confidence=0.9, labels=names)
```

### `by=`: groups with their own symbols

The lines are calculated from all subjects together.

```python
ts.plot.bland_altman(pressure, "wrist", "arm", by="sex", labels=names)
```

### `panels=`: lines for each group

```python
ts.plot.bland_altman(pressure, "wrist", "arm", panels="sex", labels=names)
```

### `symbols=` and `colors=`: the style of the points

```python
ts.plot.bland_altman(
    pressure,
    "wrist",
    "arm",
    by="sex",
    symbols={"Women": "circle", "Men": "square"},
    colors={"Women": "#a84300", "Men": "#1b3f7a"},
    labels=names,
)
```

### `y_lines=`: an acceptance limit

Define the largest acceptable difference before you look at the data:

```python
ts.plot.bland_altman(
    pressure,
    "wrist",
    "arm",
    y_lines={15: "Largest allowed difference", -15: ""},
    labels=names,
)
```

### `marks=`: highlight subjects

A mark draws a symbol on the points of selected subjects. It requires `id`, the column that
identifies the subject.

```python
ts.plot.bland_altman(
    pressure,
    "wrist",
    "arm",
    id="person",
    marks={
        "150 mmHg or more on the arm": {"where": {"arm": ">=150"}, "symbol": "square"}
    },
    labels=names,
)
```

### Errors

The figure compares two columns. If your data have one row for each device, first create one
column for each device, for example with `pivot` in pandas.

```{.python .error}
ts.plot.bland_altman(pressure, "wrist")
```

A column that does not exist:

```{.python .error}
ts.plot.bland_altman(pressure, "wrist", "arms")
```
