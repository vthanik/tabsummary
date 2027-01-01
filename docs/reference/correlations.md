{{signature}}

The correlation of A with B is also that of B with A, so the table shows each pair once. Column 1 is the first row,
column 2 the second.

| Word in `stats` | Meaning |
|---|---|
| `"r"` | The correlation, from -1 to 1. 0 means no relation |
| `"r (ci)"` | With its 95% confidence interval. `"r (90% ci)"` gives another level |
| `"p-value"` | The p-value of the test that the correlation is 0 |
| `"n"` | The number of rows with both values |

## See also

| | |
|---|---|
| [`plot.heatmap`](plot/heatmap.md) | The same correlations as colors |
| [`plot.scatter`](plot/scatter.md) | Two numeric columns against each other, with their correlation |
| [`Table.numbers`](table/numbers.md) | The numbers of the table, not rounded |
| [Describe groups of subjects](../guide/describe.md#correlations-between-measurements) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject and one column for each measurement. Every row counts, even if a subject
    has several.

`columns`
:   Two or more numeric columns, in the order of the table, for example `["AGE", "WEIGHTBL"]`.

`stats`
:   What the cells show, one of the words in the table above. A list gives each its own row, for example
    `stats=["r (ci)", "p-value"]`.

`method`
:   Correlation coefficient.

    - `"pearson"`: how close the points are to a straight line.
    - `"spearman"`: Pearson correlation of the ranks. Extreme values have less effect on it.
    - `"kendall"`: Kendall tau-b, which compares all pairs of subjects. It is usually closer to 0 than Spearman, so do
      not compare the two.

`triangle`
:   Half of the table that is shown.

    - `"lower"`: each pair once, below the diagonal.
    - `"upper"`: each pair once, above the diagonal.
    - `"both"`: each pair twice.

`where`
:   Selects rows of the data, for example `where={"SEX": "F"}`. Default: all rows.
    [All conditions](../guide/order.md#select-rows-with-where).

`labels`
:   Labels for your columns, for example `labels={"AGE": "Age (years)"}`. Default: the labels of the data frame, or
    the names of the columns.

## Examples

`penguins` contains the measurements of 344 penguins. Two of them were not measured.

```python
import pandas as pd
import tabsummary as ts

penguins = pd.read_csv("data/penguins.csv")
body = ["bill_length", "bill_depth", "flipper_length", "body_mass"]
names = {
    "bill_length": "Bill length",
    "bill_depth": "Bill depth",
    "flipper_length": "Flipper length",
    "body_mass": "Body mass",
}
ts.correlations(penguins, body, labels=names)
```

The `0.87` in the last row is the correlation of body mass with column 3, the flipper length. The correlation of a
column with itself is always 1.

### `stats=`: the interval, the p-value and n

```python
ts.correlations(penguins, body, stats="r (90% ci)", labels=names)
```

A list gives each word its own row:

```python
table = ts.correlations(penguins, body, stats=["r", "p-value", "n"], labels=names)
table
```

A small p-value shows that the correlation is not 0. It does not show that the correlation is strong: with 342
penguins, even `-0.24` has a p-value below 0.001.

### `method=`: the correlation method

```python
ts.correlations(penguins, body, method="spearman", labels=names)
```

### `triangle=`: the other half, or both

```python
ts.correlations(penguins, body, triangle="upper", labels=names)
```

```python
ts.correlations(penguins, body, triangle="both", labels=names)
```

### `where=`: one group

In all penguins together, a longer bill is less deep. Within one species, it is deeper:

```python
ts.correlations(penguins, body[:2], where={"species": "Adelie"}, labels=names)
```

For several groups, make one table for each.

### Decimals, titles and the numbers

The result is a table with all steps for the [look](table/look.md) and the [decimals](table/precision.md):

```python
table.precision(r=".3f", p=".4f").title("Table 1", "Correlations of the measurements")
```

`.numbers` has a row for each number, not rounded:

```python
numbers = table.numbers
numbers.loc[numbers["statistic"] == "r", ["column", "versus", "value", "text"]].head(4)
```

### Errors

A column with text has no correlation:

```{.python .error}
ts.correlations(penguins, ["bill_length", "species"])
```

One column alone has no pair:

```{.python .error}
ts.correlations(penguins, ["bill_length"])
```

## Calculation

- Each pair uses all rows with both values, as `PROC CORR` in SAS does. If values are missing in different rows, the
  number of rows differs between the pairs, and the note gives the lowest and the highest.
- The p-value of Pearson and Spearman comes from the t distribution. That of Kendall comes from the normal
  distribution.
- The confidence interval of Pearson and Spearman uses Fisher's z with the bias adjustment of SAS (`FISHER`).
  `cor.test` in R does not adjust, so its limits differ a little. The interval of Kendall comes from its asymptotic
  standard error.
- `NE`, not estimable, stands for the correlation of a column with a single value, for an interval with fewer than 4
  rows, and for a p-value with fewer than 3.
