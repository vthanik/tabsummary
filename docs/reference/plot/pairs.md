{{signature}}

## See also

| | |
|---|---|
| [`plot.scatter`](scatter.md) | Two numeric columns against each other, with a regression line |
| [`plot.heatmap`](heatmap.md) | The correlations as colors, also for many columns |
| [`correlations`](../correlations.md) | The correlations as a table, with intervals and p-values |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Relationship between two variables](../../guide/figures/two-numbers.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject and one column for each measurement.

`columns`
:   Three to eight numeric columns, in the order of the figure. The first is at the left, the last at
    the bottom.

    - A list of columns, for example `["ALT", "AST", "BILI"]`. The axis shows the label of the column,
      or its name.
    - A dictionary with your own labels, for example `{"ALT": "ALT (U/L)", "AST": "AST (U/L)", "BILI":
      "Bilirubin (umol/L)"}`.

`correlation`
:   Correlation coefficient above each plot, calculated from all subjects with both values.

    - `"pearson"` or `True`: how close the points are to a straight line. The default.
    - `"spearman"`: Pearson correlation of the ranks. Extreme values have less effect on it.
    - `"kendall"`: Kendall tau-b, which compares all pairs of subjects.
    - `False`: none.

`scale`
:   Scale of all axes, `"linear"` or `"log"`. On a log axis, the Pearson correlation uses the logarithms.

## Examples

`penguins` has the measurements of 344 penguins of three species.

```python
import pandas as pd
import tabsummary as ts

penguins = pd.read_csv("data/penguins.csv")
sizes = {
    "bill_length": "Bill length (mm)",
    "bill_depth": "Bill depth (mm)",
    "flipper_length": "Flipper (mm)",
    "body_mass": "Body mass (g)",
}
```

### `columns`: one plot for each pair

Every column of the figure shares its horizontal axis, every row its vertical axis:

```python
ts.plot.pairs(penguins, columns=sizes)
```

### `by=`: a color for each group

The correlation above each plot still uses all points. Over all penguins together, longer bills are
less deep. Within each species, longer bills are deeper:

```python
ts.plot.pairs(penguins, sizes, by="species")
```

### `correlation=`: another coefficient

```python
ts.plot.pairs(penguins, sizes, by="species", correlation="spearman")
```

Kendall tau-b is usually closer to 0 than the other two. The note names the coefficient:

```python
ts.plot.pairs(
    penguins, ["bill_length", "bill_depth", "flipper_length"], correlation="kendall"
)
```

For p-values and confidence intervals, use [`correlations`](../correlations.md).

### `scale="log"`: laboratory values

Laboratory values are often skewed, so a log axis shows them better. The data have one row for
each laboratory value. `pivot` of pandas makes a column of each test:

```python
adlb = pd.read_csv("data/adlb.csv")
week_24 = adlb[adlb["AVISIT"] == "Week 24"]
tests = week_24.pivot(index="USUBJID", columns="PARAMCD", values="AVAL").reset_index()
ts.plot.pairs(tests, ["ALT", "BILI", "CREAT"], id="USUBJID", scale="log")
```

[Shared parameters of all figures](index.md#shared-parameters)

### Errors

Two columns are a single scatter plot:

```{.python .error}
ts.plot.pairs(penguins, ["bill_length", "bill_depth"])
```
