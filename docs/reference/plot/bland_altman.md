{{signature}}

## See also

| | |
|---|---|
| [`plot.scatter`](scatter.md) | One column against another, with the correlation |
| [`plot.roc`](roc.md) | How well does a test find the ill? |
| [Words of all figures](index.md#words-of-all-figures) | Colors, axes, legend and size |
| [Two numbers against each other](../../guide/figures/two-numbers.md) | The guide to it |

## Parameters

`data`
:   Your table, from pandas or Polars, with one row for each person and one column for each method.
    If your data have one row for each method, turn them first, for example with `data.pivot(...)`
    in pandas. A person with several rows gives several points. A note then says that the intervals
    are too narrow.

`first`
:   The column of one method, usually the new one. The figure shows `first` minus `second`, so a
    point above 0 means that the new method measured more.

`second`
:   The column of the other method, usually the one that you trust. Both columns need the same unit.

`percent`
:   `False` shows the differences in the unit of your data. `True` shows each one as a percent of
    the mean of both values.

    Take `True` if the points spread more and more to the right, so that the difference grows with
    the value. The values must be above 0. A person with a mean of 0 is left out, and a note says
    so. With a mean below 0 you get an error.

`confidence`
:   How sure the bands around the lines are, as a number between 0 and 1. `0.90` gives narrower
    bands. The two outer lines do not move: they are always the mean difference minus and plus 1.96
    times the SD, so about 95% of all differences lie between them.

## Examples

The blood pressure of 15 people, measured on the arm and with a new device on the wrist. These
people are made up. There is one row for each person and one column for each device.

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

Each point is one person. Its height is `first=` minus `second=`. You can leave out these two words,
as the next examples do. The line in the middle is the mean difference. The two outer lines are the
limits of agreement: about 95% of all differences lie between them. The bands show how exact each
line is. Is a difference at the outer lines small enough for a doctor? The figure cannot answer
that.

```python
ts.plot.bland_altman(pressure, first="wrist", second="arm", labels=names)
```

### `x_axis=` and `y_axis=`: your own words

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

Often a large value has a large difference too. Then a percent of the value says more than the
difference in mmHg.

```python
ts.plot.bland_altman(pressure, "wrist", "arm", percent=True, labels=names)
```

### `confidence=`: another interval

It changes the bands. The outer lines stay: they always hold about 95% of the differences.

```python
ts.plot.bland_altman(pressure, "wrist", "arm", confidence=0.9, labels=names)
```

### `by=`: groups with their own symbols

The lines are still for all people together.

```python
ts.plot.bland_altman(pressure, "wrist", "arm", by="sex", labels=names)
```

### `panels=`: lines for each group

```python
ts.plot.bland_altman(pressure, "wrist", "arm", panels="sex", labels=names)
```

### `symbols=` and `colors=`: the look of the points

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

### `y_lines=`: the limit that you allow

Write the largest difference that is still good enough before you look at the data:

```python
ts.plot.bland_altman(
    pressure,
    "wrist",
    "arm",
    y_lines={15: "Largest allowed difference", -15: ""},
    labels=names,
)
```

### `marks=`: show some people

A mark puts a symbol on the point of a person. It needs the column of the person, `id=`.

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

### When something is wrong

The figure compares two columns. If your table has one row for each device, make a column for each
device first, for example with `pivot` of pandas.

```{.python .error}
ts.plot.bland_altman(pressure, "wrist")
```

A name that is not in your data stops:

```{.python .error}
ts.plot.bland_altman(pressure, "wrist", "arms")
```
