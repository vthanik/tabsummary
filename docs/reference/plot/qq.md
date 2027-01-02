{{signature}}

## See also

| | |
|---|---|
| [`plot.histogram`](histogram.md) | Distribution of a numeric variable, also with a normal curve |
| [`stat.normal_plot`](../stat/curves.md#normal_plot) | The points, the line and the band as numbers |
| [`Table.add_model`](../table/add_model.md) | Regression models as a table |
| [Change a figure](../figure.md) | Legend, axes, colors, texts and size: a method for each part |
| [Relationship between two variables](../../guide/figures/two-numbers.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with one row for each value.

`y`
:   Numeric variable, often a change or the residuals of a model. The horizontal axis shows the expected value
    of a normal distribution, in SDs from the mean. Missing values are excluded, and a note counts them.
    A list, `["albumin", "bilirubin"]`, draws a plot for each variable.

`by`
:   Variable with the groups, for example `by="TRT01A"`. Each group has its own color, symbol and line.

`id`
:   Variable that identifies the subject. The column `subject` of `plot.numbers` then says whose value it is.
    If a subject has several values in one plot, a note says so.

`log`
:   If `True`, uses the logarithms of the values, to check for a log-normal distribution. The mean, the SD, the
    line and the band are then calculated from the logarithms, and a note says so. Values of 0 or less have no
    logarithm. They are excluded, and a note counts them.

    [`.y_axis(scale="log")`](../figure/axes-and-grid.md#y_axis) changes only the axis. The line then still
    shows a normal distribution of the values themselves.

`confidence`
:   Confidence level of the band that [`.bands()`](../figure/lines-symbols-and-areas.md#bands) adds, between 0 and 1.
    Default: 0.95.

## Examples

`births` has one row for each of 189 births. `liver` has one row for each subject of a trial in a liver
disease.

```python
import pandas as pd
import tabsummary as ts

births = pd.read_csv("data/births.csv")
liver = pd.read_csv("data/liver.csv")
names = {
    "birth_weight": "Birth weight (g)",
    "bilirubin": "Bilirubin (mg/dL)",
    "smokes": "Smokes",
}
```

### `y=`: the variable to check

Each point is a child. The points of a normal distribution lie close to the line, as they do here. `y` is the
second parameter, so its name can be left out, as in the next examples:

```python
weights = ts.plot.qq(births, y="birth_weight", labels=names)
weights
```

For bilirubin, the points curve upward on the right, because a few subjects have very high values:

```python
ts.plot.qq(liver, "bilirubin", labels=names)
```

Write several variables in a list. Each has its own plot and its own axis:

```python
ts.plot.qq(liver, y=["albumin", "bilirubin"], labels=names)
```

### `.bands()`: a confidence band

Some deviation from the line is expected, mostly at the ends. For a normal distribution, each point lies
inside the band with a probability of 95%. A few of many points still lie outside. Look for a systematic bend,
not for single points.

```python
weights.bands()
```

### `log=`: check for a log-normal distribution

The logarithms of bilirubin are closer to the line, but many points are still outside the band:

```python
ts.plot.qq(liver, "bilirubin", log=True, labels=names).bands()
```

### `by=`: groups

Each group has its own mean and SD, and so its own line:

```python
smokers = {"smokes": {"No": "no", "Yes": "yes"}}
groups = ts.plot.qq(births, "birth_weight", by="smokes", levels=smokers, labels=names)
groups
```

### `.add_stats()`: the numbers behind the lines

Possible names are `"n"`, `"mean"` and `"sd"`:

```python
groups.add_stats("n", "mean", "sd")
```

`plot.results` has them not rounded, and `plot.numbers` has a row for each point:

```python
groups.results
```

### `panels=`: one plot for each value

```python
ts.plot.qq(births, "birth_weight", panels="race", labels=names).bands()
```

### `confidence=`: the confidence level

A 99% band is wider:

```python
ts.plot.qq(births, "birth_weight", confidence=0.99, labels=names).bands()
```

### `id`: the variable that identifies the subject

`plot.numbers` has the values of each point. With `id`, its column `subject` says whose point it is:

```python
known = ts.plot.qq(liver, "bilirubin", id="patient", labels=names)
known.numbers.tail()
```

### `.group()`, `.points()` and `.fit_lines()`: the look

```python
groups.group("No", color="black", marker="circle").group(
    "Yes", color="black", marker="open circle", linestyle="dashed"
)
```

A gray line behind black points:

```python
weights.points(color="black", markersize=3).fit_lines(color="gray", linewidth=3)
```

### The residuals of a model

A residual is the observed value minus the value predicted by the model. A linear model assumes that the
residuals are normally distributed, not the values. Take the residuals from the package that fits your model,
or calculate them. Here, the birth weight depends on smoking and on the weight of the mother:

```python
import numpy as np

smokes = births["smokes"] == "yes"
known = np.column_stack([np.ones(len(births)), smokes, births["mother_weight"]])
estimates = np.linalg.lstsq(known, births["birth_weight"])[0]
residuals = births.assign(residual=births["birth_weight"] - known @ estimates)
ts.plot.qq(residuals, "residual", labels={"residual": "Residual (g)"}).bands()
```

### Changes from baseline

`where` selects one visit of a trial. `subject_data` has all subjects, so a note counts those without a value:

```python
advs = pd.read_csv("data/advs.csv")
adsl = pd.read_csv("data/adsl.csv")
ts.plot.qq(
    advs,
    "CHG",
    id="USUBJID",
    subject_data=adsl,
    where={"PARAMCD": "PULSE", "AVISIT": "Week 24"},
    labels={"CHG": "Change in pulse at Week 24 (beats/min)"},
).bands()
```

### Errors

A variable with text:

```{.python .error}
ts.plot.qq(births, "smokes")
```

A confidence level is a proportion, not a percent:

```{.python .error}
ts.plot.qq(births, "birth_weight", confidence=95)
```
