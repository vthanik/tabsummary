{{signature}}

## See also

| | |
|---|---|
| [`plot.scatter`](scatter.md) | Two numeric variables against each other, with a regression line |
| [`plot.heatmap`](heatmap.md) | The correlations as colors, also for many variables |
| [`correlations`](../correlations.md) | The correlations as a table, with intervals and p-values |
| [Change a figure](../figure.md) | Legend, axes, colors, texts and size: a method for each part |
| [Relationship between two variables](../../guide/figures/two-numbers.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with one row for each subject and one variable for each measurement.

`columns`
:   Three to eight numeric variables, in the order of the figure. The first is at the left and at the
    top.

    - A list of variables, for example `["ALT", "AST", "BILI"]`. The axis shows the label of the variable,
      or its name.
    - A dictionary with your own labels, for example `{"ALT": "ALT (U/L)", "AST": "AST (U/L)", "BILI":
      "Bilirubin (umol/L)"}`.

`by`
:   Variable with the groups, for example `by="SEX"`. Each group has its own color, symbol and
    correlations. The bars of the histograms are stacked, so their height is the number in all groups.

`correlation`
:   Method for the correlations above the diagonal, calculated from the subjects with both values.

    - `"pearson"`: how close the points are to a straight line. Sensitive to extreme values. The
      default.
    - `"spearman"`: based on the ranks. Extreme values have less effect on it.
    - `"kendall"`: Kendall tau-b, based on pairs of subjects. Usually closer to 0.

`log`
:   Log axes, `True` for all variables or a list with some of them, for example `["ALT", "BILI"]`. The
    Pearson correlation then uses the logarithms. Subjects with a value of 0 or less in such a variable
    are excluded, and a note counts them.

`id`
:   Variable that identifies the subject. The variable `subject` of `plot.numbers` then says whose point it
    is.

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

### `columns=`: a row and a column of plots for each

A histogram shows the values of each variable. The scatter plots are below it, the correlations above:

```python
plot = ts.plot.pairs(penguins, columns=sizes)
plot
```

`plot.results` has all statistics as numbers, also the confidence intervals and p-values:

```python
plot.results.head(5)
```

### `by=`: a color for each group

Over all penguins together, longer bills are less deep: the correlation is −0.24. Within each species,
longer bills are deeper:

```python
ts.plot.pairs(penguins, sizes, by="species")
```

### `correlation=`: another method

The Spearman correlation uses the ranks of the values, so extreme values have little effect:

```python
ts.plot.pairs(penguins, sizes, by="species", correlation="spearman")
```

The note names the method. Kendall tau-b is usually closer to 0 than the other two:

```python
ts.plot.pairs(
    penguins, ["bill_length", "bill_depth", "flipper_length"], correlation="kendall"
)
```


### `log=`: laboratory values

Laboratory values are often skewed, so a log axis shows them better. The data have one row for
each laboratory value. `pivot` of pandas makes a variable of each test:

```python
adlb = pd.read_csv("data/adlb.csv")
week_24 = adlb[adlb["AVISIT"] == "Week 24"]
tests = week_24.pivot(index="USUBJID", columns="PARAMCD", values="AVAL").reset_index()
names = {"ALT": "ALT (U/L)", "BILI": "Bilirubin (umol/L)", "CREAT": "Creatinine (umol/L)"}
ts.plot.pairs(tests, names, id="USUBJID", log=True)
```

A list keeps the other axes linear:

```python
ts.plot.pairs(tests, names, id="USUBJID", log=["ALT", "BILI"])
```

### `id`: the variable that identifies the subject

`plot.numbers` has the values of each point. With `id`, its column `subject` says whose point it is:

```python
known = ts.plot.pairs(tests, names, id="USUBJID")
known.numbers.head()
```

### `subject_data=`: groups from another data frame

`tests` has no variable with the treatment. `adsl` has it, with one row for each subject:

```python
adsl = pd.read_csv("data/adsl.csv")
ts.plot.pairs(tests, names, id="USUBJID", by="TRT01A", subject_data=adsl, log=True)
```

### `where=`: select rows

Only two of the three species:

```python
ts.plot.pairs(
    penguins, sizes, by="species", where={"species": ["Adelie", "Gentoo"]}
)
```

### `levels=`: order and names of the groups

The key is the new name, and the value the one in the data:

```python
ts.plot.pairs(
    penguins,
    sizes,
    by="species",
    levels={"species": {"Gentoo penguins": "Gentoo", "Adelie penguins": "Adelie"}},
)
```

### `labels=`: label the variables

With a list in `columns`, `labels` gives the names of the axes. A variable without a label keeps its own name:

```python
ts.plot.pairs(
    penguins,
    ["bill_length", "bill_depth", "body_mass"],
    labels={"bill_length": "Bill length (mm)", "body_mass": "Body mass (g)"},
)
```

### Other statistics

`.add_stats()` chooses what is printed above the diagonal: `"r"`, `"n"`, `"r ci"` or `"p-value"`. If the
statistics of the groups have no room, the figure prints those of all subjects, and a note says so:

```python
ts.plot.pairs(penguins, sizes).add_stats("r", "r ci", "p-value")
```

### One axis

An axis belongs to a variable of the data, so say which one with `panel=`:

```python
(
    ts.plot.pairs(penguins, sizes, by="species")
    .x_axis(ticks=[3000, 4500, 6000], panel="Body mass (g)")
    .points(markersize=2)
)
```

### Errors

Two variables are a single scatter plot:

```{.python .error}
ts.plot.pairs(penguins, ["bill_length", "bill_depth"])
```
