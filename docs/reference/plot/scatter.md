{{signature}}

## See also

| | |
|---|---|
| [`plot.pairs`](pairs.md) | Each two of several variables, as a matrix of plots |
| [`plot.bland_altman`](bland_altman.md) | Agreement of two methods |
| [`correlations`](../correlations.md) | Correlations of several variables as a table |
| [`Table.add_model`](../table/add_model.md) | Regression models with several predictors, as a table |
| [Change a figure](../figure.md) | Legend, axes, colors, texts and size: a method for each part |
| [Relationship between two variables](../../guide/figures/two-numbers.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame. Each row is a point, usually a subject.

`x`
:   Variable of numbers or dates for the horizontal axis, for example `x="AGE"`. Text is an error.

`y`
:   Variable of numbers or dates for the vertical axis, usually the outcome. Rows without `x` or `y` are
    excluded, and a note counts them.

`by`
:   Variable with the groups, for example `by="TRT01A"`. Each group has its own color, symbol, line and
    statistics.

`id`
:   Variable that identifies the subject. The column `subject` of `plot.numbers` then says whose point it
    is. If a subject has several rows, a note says that the intervals and p-values treat them as
    independent.

`label_points`
:   Subjects to name in the plot, for example `label_points=["130", "133"]`. Requires `id`. If a subject has several
    points, each has the name.

    A name stands beside its point, or farther away with a line to it. A note counts the names that do not
    fit. [`.data_labels()`](../figure/legend-and-texts.md#data_labels) changes their look.

`fit`
:   Line through the points of each group. A line needs at least 3 points with different values of `x`.

    - `"linear"`: least-squares regression line, with its confidence interval as a band. The figure
      also prints the slope. If `x` is a date, it is the slope per day.
    - `"loess"`: smooth curve that follows the points, without a band. Use it to check whether a
      straight line is appropriate.

    Default: no line.

`correlation`
:   Method for the correlation.

    - `"pearson"`: how close the points are to a straight line. Sensitive to extreme values.
    - `"spearman"`: based on the ranks. For relations that rise or fall but are not straight, and for
      data with extreme values.
    - `"kendall"`: based on pairs, for small samples and many ties. Usually closer to 0.

    To print no correlation, choose the other statistics with [`.add_stats()`](../figure/legend-and-texts.md#add_stats),
    for example `.add_stats("n")`.

`log`
:   Axis with logarithms: `"x"`, `"y"` or `"xy"`. The line, the slope and the Pearson correlation are
    then calculated from the logarithms, and a note says so. Values of 0 or less have no logarithm.
    They are excluded, and a note counts them.

    [`.x_axis(scale="log")`](../figure/axes-and-grid.md#x_axis) changes only the axis. The line and the
    correlation still use the values themselves.

`confidence`
:   Confidence level, between 0 and 1: `confidence=0.90` gives 90% intervals. It applies to the band,
    the slope and the correlation. Default: 0.95.

## Examples

`births` has one row for each of 189 births. `liver` has one row for each subject of a trial in a liver
disease.

```python
import pandas as pd
import tabsummary as ts

births = pd.read_csv("data/births.csv")
births["mother_kg"] = births["mother_weight"] * 0.4536
liver = pd.read_csv("data/liver.csv")
```

### `x=` and `y=`: two variables

`x` and `y` are the second and third parameters, so their names can be left out, as in the next examples:

```python
names = {"mother_kg": "Weight of the mother (kg)", "birth_weight": "Birth weight (g)"}
ts.plot.scatter(births, x="mother_kg", y="birth_weight", labels=names)
```

A correlation `r` of 1 means that all points lie on a rising straight line, 0 that there is no linear
relation, and -1 that they lie on a falling line.

### `fit=`: a regression line

The band is the confidence interval of the mean of `y` at each value of `x`. The slope is the change of
`y` when `x` is higher by 1, here in grams for each kilogram:

```python
ts.plot.scatter(births, "mother_kg", "birth_weight", fit="linear", labels=names)
```

### `by=`: groups

Each group has its own line and its own statistics:

```python
names["smokes"] = "Smokes"
smokers = {"smokes": {"No": "no", "Yes": "yes"}}
groups = ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    by="smokes",
    fit="linear",
    levels=smokers,
    labels=names,
)
groups
```

### `.add_stats()`: which results are printed

Possible names are `"n"`, `"r"` and `"p-value"`, and with `fit="linear"` also `"slope"`, `"intercept"` and
`"r squared"`, in the order that you want. The p-value tests whether the correlation is 0:

```python
groups.add_stats("n", "r", "r squared")
```

A dictionary sets your own label, and `loc` puts the results into a corner of the plot:

```python
ts.plot.scatter(
    births, "mother_kg", "birth_weight", fit="linear", labels=names
).add_stats({"r": "Correlation"}, {"slope": "Grams per kg"}, loc="upper right")
```

`.add_stats(visible=False)` prints none of them. `plot.results` always has all, not rounded:

```python
groups.results
```

### `fit=`: a smooth curve

With `fit="loess"`, the curve follows the points. It rises steeply at first and then levels off, so a straight line does not
describe these data well:

```python
units = {
    "bilirubin": "Bilirubin (mg/dL)",
    "copper": "Copper in the urine (ug a day)",
    "albumin": "Albumin (g/dL)",
}
ts.plot.scatter(liver, "bilirubin", "copper", fit="loess", labels=units)
```

### `log=`: logarithms on both axes

Most of these subjects have low values. On log axes they spread out. The line and the correlation are
then calculated from the logarithms:

```python
ts.plot.scatter(
    liver, "bilirubin", "copper", log="xy", fit="linear", labels=units
)
```

### `correlation=`: the correlation method

The default is `"pearson"`. `"spearman"` uses the ranks, so it is less affected by extreme values and
does not change with a log axis:

```python
ts.plot.scatter(liver, "bilirubin", "copper", correlation="spearman", labels=units)
```

`"kendall"` compares all pairs of subjects:

```python
ts.plot.scatter(liver, "bilirubin", "copper", correlation="kendall", labels=units)
```

### Two variables with the same unit

If both labels end with the same unit in parentheses, the axes share their limits, and a thin line shows
where both values are equal. Points below it are subjects whose blood pressure decreased:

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

### Many points at the same position

Counts and rounded values often coincide. One larger symbol then stands for several points, so that none is
hidden and none is moved. A note names the largest number:

```python
habits = pd.read_csv("data/adsu.csv")
ts.plot.scatter(
    habits,
    "CUPS",
    "ALCUNITS",
    correlation="kendall",
    labels={"CUPS": "Cups of coffee a day", "ALCUNITS": "Units of alcohol a week"},
)
```

### `.points()` and `.group()`: symbols and colors

`.points()` changes all symbols. `.group()` changes one group, also in the legend:

```python
groups.points(markersize=4, alpha=1).group("No", marker="open circle").group(
    "Yes", marker="triangle", color="firebrick"
)
```

### `.fit_lines()` and `.bands()`: the line and its interval

For printing without colors, give each group its own type of line:

```python
groups.fit_lines(group="Yes", linestyle="dashed")
```

Lines without their bands:

```python
groups.bands(visible=False).fit_lines(linewidth=2.5)
```

### `.add_points()`: highlight some subjects

Select the rows and draw them once more with another symbol, here the subjects who died:

```python
died = liver[liver["outcome"] == "died"]
ts.plot.scatter(liver, "bilirubin", "albumin", log="x", labels=units).add_points(
    died, x="bilirubin", y="albumin", label="Died", marker="cross", color="firebrick"
)
```

### `label_points=`: name some subjects

`id` is the variable with the names. Here: the mothers of the heaviest baby and of the two lightest:

```python
ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    id="mother",
    label_points=["130", "131", "132"],
    labels=names,
)
```

### `id`: the variable that identifies the subject

`plot.numbers` has the values of each point. With `id`, its column `subject` says whose point it is:

```python
known = ts.plot.scatter(
    births, "mother_kg", "birth_weight", id="mother", labels=names
)
known.numbers.head()
```

### `.add_refline()`: limits

```python
ts.plot.scatter(births, "mother_kg", "birth_weight", labels=names).add_refline(
    y=2500, label="Low birth weight"
).add_refline(x=45, label="45 kg")
```

### `panels=`: one plot for each value

Each plot has its own line and its own row of results:

```python
penguins = pd.read_csv("data/penguins.csv")
ts.plot.scatter(
    penguins,
    "bill_length",
    "bill_depth",
    panels="species",
    fit="linear",
    labels={"bill_length": "Length of the bill", "bill_depth": "Depth of the bill"},
)
```

### Dates

A variable of dates gives an axis of dates. Convert text to dates first. With `fit="linear"`, the slope is the
change per day:

```python
dm = pd.read_csv("data/dm.csv")
dm["RFXSTDTC"] = pd.to_datetime(dm["RFXSTDTC"])
ts.plot.scatter(
    dm,
    "RFXSTDTC",
    "AGE",
    by="ARM",
    levels={"ARM": ["Placebo", "Xanomeline Low Dose", "Xanomeline High Dose"]},
    fit="linear",
    labels={"RFXSTDTC": "Start of treatment", "AGE": "Age (years)", "ARM": "Treatment"},
).bands(visible=False)
```

### `confidence=`: the confidence level

```python
ts.plot.scatter(
    births, "mother_kg", "birth_weight", fit="linear", confidence=0.99, labels=names
)
```

### Errors

A line must be calculated first:

```{.python .error}
ts.plot.scatter(births, "mother_kg", "birth_weight").fit_lines(color="black")
```

A subject that does not exist:

```{.python .error}
ts.plot.scatter(births, "mother_kg", "birth_weight", id="mother", label_points=["500"])
```

Two variables are required:

```{.python .error}
ts.plot.scatter(births, "mother_kg")
```

A variable with text:

```{.python .error}
ts.plot.scatter(births, "mother_kg", "smokes")
```
