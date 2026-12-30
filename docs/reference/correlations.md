{{signature}}

## See also

| | |
|---|---|
| [`plot.heatmap`](plot/heatmap.md) | The same correlations as colors |
| [`plot.scatter`](plot/scatter.md) | Two numeric columns against each other, with their correlation |
| [`summary`](summary.md) | Descriptive statistics of the subjects |
| [`Result.stats`](stats.md) | Choose what the cells show |
| [Describe groups of subjects](../guide/describe.md#correlations-between-measurements) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject and one column for each measurement. Every row counts,
    even if a subject has several.

`columns`
:   Two or more numeric columns, in the order of the table.

    - A list of columns, for example `["AGE", "WEIGHTBL"]`. The row label is the label of the column,
      or its name.
    - A dictionary with your own labels, for example `{"AGE": "Age (years)"}`.

`method`
:   Correlation coefficient.

    - `"pearson"`: how close the points are to a straight line.
    - `"spearman"`: Pearson correlation of the ranks. Extreme values have less effect on it.
    - `"kendall"`: Kendall tau-b, which compares all pairs of subjects. It is usually closer to 0 than
      Spearman, so do not compare the two.

`triangle`
:   Half of the table that is shown. The correlation of A with B is also that of B with A.

    - `"lower"`: each pair once, below the diagonal.
    - `"upper"`: each pair once, above the diagonal.
    - `"both"`: each pair twice.

`stars`
:   If `True`, marks small p-values with stars: \* p < 0.05, \*\* p < 0.01, \*\*\* p < 0.001. A note explains
    them.

`where`
:   Selects rows of the data, for example `where={"SEX": "F"}`. Default: all rows. [All
    conditions](../guide/order.md#select-rows-with-where).

`labels`
:   Labels for your columns, for example `labels={"AGE": "Age (years)"}`. Not needed if the data frame
    has labels already.

`confidence`
:   Confidence level of the intervals, between 0 and 1: `confidence=0.90` gives 90% intervals. It has
    an effect only if the table shows an interval, for example with `.stats("r (ci)")`.

## What the cells can show

| Statistic | Meaning |
|---|---|
| `r` | The correlation, from -1 to 1. 0 means no relation |
| `ci`, after `r` | Its confidence interval |
| `p` | The p-value of the test that the correlation is 0 |
| `n` | The number of rows with both values |

The correlation of a column with itself is always 1, so the diagonal shows `1.00`. The note below the
table gives the number of rows. If values are missing in different rows, the number differs between the
pairs, and the note gives the lowest and the highest.

## Examples

`penguins` contains the measurements of 344 penguins. Two of them were not measured.

```python
import pandas as pd
import tabsummary as ts

penguins = pd.read_csv("data/penguins.csv")
body = {
    "bill_length": "Bill length",
    "bill_depth": "Bill depth",
    "flipper_length": "Flipper length",
    "body_mass": "Body mass",
}
ts.correlations(penguins, body)
```

Column 1 is the first row, here the bill length. The `0.87` in the last row is the correlation of body
mass with column 3, the flipper length.

### `stars=`: mark small p-values

```python
ts.correlations(penguins, body, stars=True)
```

Stars show that the test found a difference from 0. They do not show that the correlation is strong: in
these 342 penguins, even `-0.24` has three stars. The SAMPL guidelines for statistical reporting prefer the
exact p-value.

### `.stats()`: add the interval and the p-value

```python
ts.correlations(penguins, body).stats("r (ci)")
```

A list gives each statistic its own row:

```python
ts.correlations(penguins, body).stats(["r", "p", "n"]).precision(r=".3f", p=".4f")
```

### `method=`: the correlation method

```python
ts.correlations(penguins, body, method="spearman")
```

Kendall, with its interval and p-value:

```python
ts.correlations(penguins, body, method="kendall").stats(["r (ci)", "p"])
```

### `triangle=`: the other half, or both

```python
ts.correlations(penguins, body, triangle="upper")
```

```python
ts.correlations(penguins, body, triangle="both")
```

### `where=`: one group

In all penguins together, a longer bill is less deep. Within one species, it is deeper:

```python
ts.correlations(
    penguins,
    ["bill_length", "bill_depth"],
    where={"species": "Adelie"},
    labels=body,
)
```

[`ts.combine`](combine.md) puts the tables of several groups below each other:

```python
ts.combine({
    species: ts.correlations(penguins, body, where={"species": species})
    for species in ["Adelie", "Gentoo"]
})
```

### `confidence=`: the level of the intervals

```python
ts.correlations(penguins, body, confidence=0.90).stats("r (ci)")
```

### `.tables`: the numbers of each pair

`.tables["correlations"]` has one row for each pair, not rounded. A heat map of the same columns has the
same numbers.

```python
ts.correlations(penguins, body).tables["correlations"]
```

### The subjects of a study

After `ts.subject_data`, the subjects and labels are already defined. All groups count together. For
one group, use `where`.

```python
adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
safety.correlations({"AGE": "Age", "WEIGHTBL": "Weight", "HEIGHTBL": "Height"})
```

### Errors

A column with text has no correlation:

```{.python .error}
ts.correlations(penguins, ["bill_length", "species"])
```

## Calculation

- Each pair uses all rows with both values, as `PROC CORR` in SAS does.
- The p-value of Pearson and Spearman comes from the t distribution. That of Kendall comes from the normal
  distribution.
- The confidence interval of Pearson and Spearman uses Fisher's z with the bias adjustment of SAS
  (`FISHER`). `cor.test` in R does not adjust, so its limits differ a little. The interval of Kendall comes
  from its asymptotic standard error.
- `NE`, not estimable, stands for the correlation of a column with a single value, for an interval with fewer
  than 4 rows, and for a p-value with fewer than 3.
