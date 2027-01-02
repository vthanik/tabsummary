# SAS and R equivalents

You know the name of a method in SAS or R and want to use it here, or a reviewer asks which method a table used. This
page helps with both.

## Find a method

`ts.stat.find` looks up a statistic by its name in SAS or R:

```python
import pandas as pd
import tabsummary as ts

ts.stat.find("PROC FREQ RISKDIFF")
```

```python
ts.stat.find("wilcox.test")
```

The table lists all methods. The column **Here** shows how to ask for the method in a table, then the function in
`ts.stat`. The SAS and R names are there for orientation. Similar names do not always mean identical methods: the
documentation of each function says which option gives the same result.

{{catalogue}}

## The numbers behind a table

`.numbers` is a data frame with every result of a table, not rounded, one in each row. Use it to compare a table with
the output of SAS or R:

```python
lung = pd.read_csv("data/lung.csv")
table = (
    ts.table(lung, id="patient", columns="sex")
    .add_summary("age", stats="mean (sd)")
    .add_comparison("difference (ci)", "p-value", reference="Women")
)
table.numbers[["row", "group", "versus", "statistic", "value", "method"]]
```

| Column | Meaning |
|---|---|
| `page`, `within` | The page and the row group |
| `kind` | The kind of number, such as `summary`, `count`, `rate` or `comparison` |
| `row` | The printed row with the labels above it, such as `Sex, n (%) > F` |
| `column`, `level` | Your variable and its value, such as `SEX` and `F` |
| `group`, `versus` | The column of the table, such as `Placebo`, and the group that it is compared with. Two labels stand in one text, `Placebo \| F` |
| `statistic` | The name of the number, such as `mean` or `mean ci low` |
| `value`, `text` | The number without rounding, and as it is printed |
| `count`, `denominator` | For a percent, the two numbers behind it |
| `method`, `confidence` | The method, and the level of a confidence interval |

These numbers stand in SAS and R here:

| Table | `statistic` | SAS (ODS table) | R |
|---|---|---|---|
| `add_survival` | `median`, `q1`, `q3` | `Quartiles` | `quantile()` |
| | `event-free` | `ProductLimitEstimates` | `summary()` of `survfit()` |
| | `events`, `censored` | `CensoredSummary` | `glance()` |
| `add_model` | `difference`, also for the slope of a number | `ParameterEstimates` | `tidy()` |
| | `odds ratio` | `OddsRatios` | `tidy(exponentiate = TRUE)` |
| | `hazard ratio` | `HazardRatios` | `tidy(exponentiate = TRUE)` |
| | `mean`, the adjusted mean | `LSMeans` | `emmeans()` |

For a single number of a table, `.explain()` names the subjects and the method behind it, see [Common
questions](questions.md#how-do-i-see-which-subjects-are-behind-a-number).
