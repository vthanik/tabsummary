{{signature}}

## See also

| | |
|---|---|
| [`plot.pairs`](pairs.md) | Each pair of several columns, as a triangle of plots |
| [`plot.bland_altman`](bland_altman.md) | Agreement of two methods |
| [`plot.heatmap`](heatmap.md) | Percents, means or correlations as colors |
| [`model`](../model.md) | Regression models, with odds ratios, hazard ratios or adjusted means |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Relationship between two variables](../../guide/figures/two-numbers.md) | User guide |

## Parameters

`data`
:   Data frame. Each row is a point, usually a subject.

`x`
:   Column of numbers or dates on the horizontal axis, usually the explanatory variable. Dates give a
    [calendar axis](../../guide/figures.md#dates-on-an-axis).

`y`
:   Column of numbers or dates on the vertical axis, usually the outcome. Rows without `x` or `y` are
    excluded, and a note counts them.

`line`
:   Line through the points of each group. Requires at least 3 points.

    - `False`: no line.
    - `True` or `"straight"`: least squares regression line, with its confidence band. A note gives
      the slope. If `x` is a date, it is the slope per day.
    - `"smooth"`: LOESS curve, without a band. Use it to check whether a straight line is
      appropriate.

`bands`
:   A straight line has a confidence band. `False` removes it. A `"smooth"` line has none, so `True`
    raises an error there.

`correlation`
:   Correlation coefficient, shown in a note, in the legend or above each panel.

    - `"pearson"` or `True`: linear association. Sensitive to extreme values.
    - `"spearman"`: based on ranks, for monotonic associations and data with extreme values.
    - `"kendall"`: based on pairs, for small samples and many ties. Usually closer to 0.
    - `False`: none.

`confidence`
:   Confidence level, between 0 and 1: `confidence=0.90` gives 90% intervals. It applies to the
    band, the slope and the correlation.

`legend_numbers`
:   Results in the legend, beside the name of each group.

    - `True`: all available results.
    - `False`: names only.
    - `"n"`: the number of points, or of subjects if there are panels.
    - `"r"`: the correlation.
    - `"slope"`: the slope of the line.
    - A list of these, for example `["n", "r"]`.
    - A Python format, for example `"{r:.2f} ({low:.2f}, {high:.2f})"`.
    - A dictionary with your own headings. Each value is the name of a result or a format.

## Examples

`births` has one row for each of 189 births. `liver` has one row for each subject of a trial in
a liver disease.

```python
import pandas as pd
import tabsummary as ts

births = pd.read_csv("data/births.csv")
births["mother_kg"] = births["mother_weight"] * 0.4536
liver = pd.read_csv("data/liver.csv")
```

### Two columns

`x` is the horizontal and `y` the vertical axis. These are the second and third parameters, so
their names can be left out, as in the next examples. The note states the correlation: 1 means
that all points lie on a rising line, and 0 that there is no linear relation.

```python
names = {"mother_kg": "Weight of the mother (kg)", "birth_weight": "Birth weight (g)"}
ts.plot.scatter(births, x="mother_kg", y="birth_weight", labels=names)
```

### Two columns with the same unit

If both labels end with the same unit in parentheses, the axes share their limits. The thin line
shows where both values are equal. Points below it are subjects whose blood pressure decreased:

```python
advs = pd.read_csv("data/advs.csv")
ts.plot.scatter(
    advs,
    "BASE",
    "AVAL",
    id="USUBJID",
    where={"PARAMCD": "SYSBP", "AVISIT": "Week 8"},
    labels={"BASE": "Baseline (mmHg)", "AVAL": "Week 8 (mmHg)"},
)
```

Without the units, each axis has its own limits, and there is no such line.

### `by=`: groups

Each group has its own color, symbol and correlation:

```python
names["smokes"] = "Smokes"
smokers = {"smokes": {"No": "no", "Yes": "yes"}}
ts.plot.scatter(
    births, "mother_kg", "birth_weight", by="smokes", levels=smokers, labels=names
)
```

### `line=`: add a regression line

`True` or `"straight"` draws a regression line with its confidence band.

```python
ts.plot.scatter(births, "mother_kg", "birth_weight", line=True, labels=names)
```

With groups, each one has its own line:

```python
ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    by="smokes",
    line="straight",
    levels=smokers,
    labels=names,
)
```

`"smooth"` draws a curve that follows the points. It shows whether a straight line is
appropriate.

```python
ts.plot.scatter(births, "mother_kg", "birth_weight", line="smooth", labels=names)
```

### `bands=False`: remove the confidence band

```python
ts.plot.scatter(
    births, "mother_kg", "birth_weight", line=True, bands=False, labels=names
)
```

### `correlation=`: the correlation method

The default is `"pearson"`. `"spearman"` uses the ranks, so it is less affected by extreme
values:

```python
units = {"bilirubin": "Bilirubin (mg/dL)", "copper": "Copper in the urine (ug a day)"}
ts.plot.scatter(liver, "bilirubin", "copper", correlation="spearman", labels=units)
```

`"kendall"` compares all pairs of subjects:

```python
ts.plot.scatter(liver, "bilirubin", "copper", correlation="kendall", labels=units)
```

`False` omits the correlation:

```python
ts.plot.scatter(liver, "bilirubin", "copper", correlation=False, labels=units)
```

### `confidence=`: the confidence level

The level applies to the band and the interval of the correlation.

```python
ts.plot.scatter(
    births, "mother_kg", "birth_weight", line=True, confidence=0.99, labels=names
)
```

### `x_axis=` and `y_axis=`: log axes

Most subjects have low values. Log axes spread them out. The line and the correlation are then
calculated from the logarithms.

```python
ts.plot.scatter(
    liver,
    "bilirubin",
    "copper",
    line=True,
    x_axis={"scale": "log"},
    y_axis={"scale": "log"},
    labels=units,
)
```

### `marks=`: highlight subjects

A mark draws a symbol on the points of selected subjects, here those who died. It requires `id`,
the column that identifies the subject.

```python
ts.plot.scatter(
    liver,
    "bilirubin",
    "albumin",
    id="patient",
    marks={
        "Died": {"where": {"outcome": "died"}, "symbol": "cross", "color": "#a84300"}
    },
    x_axis={"scale": "log"},
    labels={"bilirubin": "Bilirubin (mg/dL)", "albumin": "Albumin (g/dL)"},
)
```

### `x_lines=` and `y_lines=`: reference lines

```python
ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    x_lines={45: "45 kg"},
    y_lines={2500: "Low birth weight"},
    labels=names,
)
```

### `symbols=` and `line_types=`: the style of the groups

```python
ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    by="smokes",
    line=True,
    levels=smokers,
    symbols={"No": "circle", "Yes": "triangle"},
    line_types={"No": "solid", "Yes": "dashed"},
    labels=names,
)
```

### `panels=`: one panel for each value

```python
ts.plot.scatter(
    births, "mother_kg", "birth_weight", panels="race", line=True, labels=names
)
```

### `legend_numbers=`: statistics in the legend

`"r"` is the correlation, `"slope"` the slope of the line, and `"n"` the number of points. A
dictionary sets the heading and the digits of each:

```python
ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    by="smokes",
    legend_numbers={
        "n": "n",
        "r (95% CI)": "{r:.2f} ({low:.2f}, {high:.2f})",
    },
    labels=names,
)
```

### Errors

A log axis requires values above 0. The change in weight can be 0 or negative:

```{.python .error}
lung = pd.read_csv("data/lung.csv")
ts.plot.scatter(lung, "age", "weight_loss", y_axis={"scale": "log"})
```

Two columns are required:

```{.python .error}
ts.plot.scatter(births, "mother_kg")
```
