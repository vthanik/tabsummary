# Counts and distributions

These figures show the number of subjects in each category and the distribution of numeric values.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adlb = pd.read_csv("data/adlb.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)
```

## Bar charts

Give the column to count and the column with the groups. Here: the best response of the tumor. The legend has
the number of patients in each group, which is 100%:

```python
cancer = pd.read_csv("data/cancer_adsl.csv")
response = ts.plot.bars(
    cancer,
    "BOR",
    by="TRT01P",
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"BOR": "Best response"},
    compare="Chemotherapy",
)
response.intervals()
```

`.intervals()` draws the confidence intervals. With `compare`, `.add_bracket()` prints a p-value:

```python
response.add_bracket("Chemotherapy", "New drug", x="PD", text="p = {p}")
```

`stack=True` puts the categories of each group into one bar that adds up to 100%:

```python
ts.plot.bars(
    cancer,
    "BOR",
    by="TRT01P",
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    stack=True,
    labels={"BOR": "Best response"},
)
```

### Adverse events by severity

A column name in `stack` divides each bar by its categories. Each patient is counted once per event, at the
maximum severity. `panels` with the column of the treatment draws one plot for each group:

```python
safety.plot.bars(
    adae,
    "AEDECOD",
    where={"TRTEMFL": "Y"},
    stack="AESEV",
    panels="TRT01A",
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    at_least="10%",
    labels={"AEDECOD": "Adverse event", "AESEV": "Severity"},
)
```

Without `panels`, the bars of the groups stand side by side.

## Histograms

A histogram shows how the values of a column are spread. `binwidth` is the width of a bar, here five years.
Each treatment has its own plot, and all have the same axes:

```python
safety.plot.histogram("AGE", binwidth=5, labels={"AGE": "Age (years)"})
```

`curve="normal"` draws the normal distribution with the same mean and SD over the bars:

```python
safety.plot.histogram(
    "AGE", binwidth=5, curve="normal", labels={"AGE": "Age (years)"}
).layout(columns=3)
```

For a bar for each month, a smooth curve, numbers instead of percent, and more, see
[`ts.plot.histogram`](../../reference/plot/histogram.md).

## Box plots

The box contains the middle half of the values, and the line inside it is the median. One box for each
treatment, with a diamond for the mean:

```python
safety.plot.boxplot("AGE", labels={"AGE": "Age (years)"}).means()
```

`x` is the column with the visits. The treatments then stand side by side at each visit. On a log axis, a few
high values do not make the boxes small:

```python
alt = safety.plot.boxplot(
    adlb,
    "AVAL",
    x="AVISIT",
    where={"PARAMCD": "ALT"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AVAL": "ALT (U/L)", "AVISIT": "Visit"},
)
alt.y_axis(scale="log")
```

With many groups, the rows below need much space. `beside=True` puts each number right below its box:

```python
alt.y_axis(scale="log").axis_table("n", "median", beside=True)
```

The whiskers end at the most extreme value within 1.5 times the interquartile range. To change them, use
`whiskers="min, max"` or `whiskers="p5, p95"`. For p-values, every value as a point, and more, see
[`ts.plot.boxplot`](../../reference/plot/boxplot.md).

## Cumulative distribution

At each value on the x axis, the curve shows the percentage of patients with this change or a smaller one.
`at` marks a value that matters, and prints how many patients of each treatment reach it:

```python
safety.plot.ecdf(
    advs,
    "CHG",
    where={"PARAMCD": "SYSBP", "AVISIT": "Week 24"},
    at={"10 mmHg lower": -10},
    labels={"CHG": "Change in systolic blood pressure (mmHg)"},
)
```

`count="at or above"` counts the higher values instead. For more, see
[`ts.plot.ecdf`](../../reference/plot/ecdf.md).

## Heat maps

A stronger color means a higher percentage of the group:

```python
safety.plot.heatmap(
    adae,
    "AEBODSYS",
    where={"TRTEMFL": "Y"},
    at_least="10%",
    labels={"AEBODSYS": "System organ class"},
)
```

With a list of numeric columns, the heat map shows their correlations.
[`ts.correlations`](../../reference/correlations.md) gives the same numbers as a table:

```python
liver = pd.read_csv("data/liver.csv")
ts.plot.heatmap(
    liver,
    ["bilirubin", "albumin", "cholesterol", "copper", "platelets"],
    correlation="spearman",
)
```

## Parameters

All parameters: [`ts.plot.bars`](../../reference/plot/bars.md), [`ts.plot.radar`](../../reference/plot/radar.md), [`ts.plot.histogram`](../../reference/plot/histogram.md), [`ts.plot.boxplot`](../../reference/plot/boxplot.md), [`ts.plot.ecdf`](../../reference/plot/ecdf.md), [`ts.plot.heatmap`](../../reference/plot/heatmap.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
