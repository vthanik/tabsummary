---
description: For users of the R package gtsummary who write Python. The functions side by side, what is the same, and what gives another result.
---

# For users of gtsummary

You know [gtsummary](https://www.danieldsjoberg.com/gtsummary/) from R and need the same tables in Python. This
page shows which function does what here, and where the results differ.

## The same table twice

In R:

```r
library(gtsummary)

lung |>
  tbl_summary(
    by = sex,
    include = c(age, weight_loss),
    label = list(age ~ "Age (years)", weight_loss ~ "Weight loss (pounds)")
  ) |>
  add_p()
```

In Python:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
(
    ts.summary(
        lung, {"age": "Age (years)", "weight_loss": "Weight loss (pounds)"}, by="sex"
    )
    .stats("median (q1, q3)")
    .p_values()
)
```

## The functions

The names on the left are from gtsummary 2.7.

| gtsummary | tabsummary |
|---|---|
| `tbl_summary()` | [`ts.summary()`](../reference/summary.md) |
| `tbl_hierarchical()` | [`ts.counts()`](../reference/counts.md): each subject once in each row |
| `tbl_cross()` | [`ts.crosstab()`](../reference/crosstab.md) |
| `tbl_survfit()` | [`ts.survival()`](../reference/survival.md) |
| `tbl_regression()` | [`ts.model()`](../reference/model.md): it fits the model too |
| `tbl_uvregression()` | `ts.model()` with `alone=True`: each predictor alone, beside the full model |
| `tbl_merge()`, `tbl_stack()` | [`ts.combine()`](../reference/combine.md), with `beside=True` or without |
| `tbl_strata()` | `within="stage"` for sections, or `.split_by()` in `tabreport` for pages |
| `tbl_svysummary()` | `ts.summary()` with `weights=`, `strata=` and `clusters=` |
| `add_p()` | [`.p_values()`](../reference/p_values.md) |
| `add_difference()` | [`.compare()`](../reference/compare.md) |
| `add_overall()` | `total=True` |
| `add_q()` | `.p_values(correct_for="fdr")` |
| `statistic =` | [`.stats("mean (sd)")`](../reference/stats.md) |
| `digits =` | [`.precision()`](../reference/precision.md) |
| `missing = "no"` | `missing=False` |
| `modify_header()`, `modify_spanning_header()` | [`.headings()`](../reference/headings.md) and [`.texts()`](../reference/texts.md) |
| `as_gt()` | `.gt()`, a table of `great_tables` |
| `inline_text()` | [`.cell()`](../reference/results.md) |

## What gives another result

- **The first statistics.** `tbl_summary()` shows the median and the quartiles. `ts.summary()` shows n, mean (SD),
  median, minimum and maximum, as most tables of a clinical trial do. `.stats("median (q1, q3)")` gives the
  other.
- **Yes and no.** `tbl_summary()` shows a column with only yes and no in one row. Here, both values have a row. For
  one row, use a condition: `flags={"Smokes": {"smokes": "yes"}}`.
- **The model.** `tbl_regression()` prints a model that you fitted with `glm()` or `coxph()`. `ts.model()` takes the
  data and fits it.

[Proof of the results](proof.md) lists the numbers that we compared with R and SAS, and explains each
difference.

The quartiles are the same: both packages use the rule of SAS, not the rule of `quantile()` in R.

## What is not here

There are no themes such as `theme_gtsummary_journal()`, and no model of a fitted object from `statsmodels` or
another package. If you have the estimates already, [`ts.from_numbers()`](../reference/from_numbers.md) prints
them.
