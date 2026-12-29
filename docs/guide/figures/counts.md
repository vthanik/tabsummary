# Counts and distributions

These figures show the number of subjects in each category and the distribution of numeric values.

```python
import pandas as pd
import tabular_summary as ts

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

```python
cancer = pd.read_csv("data/cancer_adsl.csv")
ts.plot.bars(
    cancer,
    "BOR",
    by="TRT01P",
    levels={"BOR": ["CR", "PR", "SD", "PD", "NE"], "TRT01P": ["Chemotherapy", "New drug"]},
    stats="percent (ci)",
    labels={"BOR": "Best response"},
)
```

`stack=True` stacks the categories of each group in one bar that adds up to 100%:

```python
ts.plot.bars(
    cancer,
    "BOR",
    by="TRT01P",
    levels={"BOR": ["CR", "PR", "SD", "PD", "NE"], "TRT01P": ["Chemotherapy", "New drug"]},
    stack=True,
    labels={"BOR": "Best response"},
)
```

### Adverse events by severity

A column name in `stack` divides each bar by its categories. Each patient is counted once per event, at the
maximum severity:

```python
safety.plot.bars(
    adae,
    "AEDECOD",
    where={"TRTEMFL": "Y"},
    stack="AESEV",
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    at_least="10%",
    labels={"AEDECOD": "Adverse event", "AESEV": "Severity"},
)
```

## Histograms

The age distribution of the patients, in bins of five years with a normal curve:

```python
safety.plot.histogram(adsl, "AGE", width=5, curve="normal", labels={"AGE": "Age (years)"})
```

`curve="kernel"` draws a kernel density estimate, which does not assume a normal distribution.

## Box plots

The box contains the middle half of the values, and the line inside it is the median:

```python
safety.plot.boxplot(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "ALT"},
    x_axis={"label": "Visit"},
    y_axis={"label": "ALT (U/L)", "scale": "log"},
)
```

The whiskers end at the most extreme value within 1.5 times the interquartile range. To change them, use
`whiskers="min, max"` or `whiskers="p5, p95"`.

## Cumulative distribution

At each value on the horizontal axis, the curve shows the percentage of patients with this change or a
smaller one:

```python
safety.plot.ecdf(
    advs,
    "CHG",
    where={"PARAMCD": "SYSBP", "AVISIT": "Week 24"},
    x_lines={-10: "10 mmHg lower"},
    x_axis={"label": "Change in systolic blood pressure (mmHg)"},
)
```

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
    method="spearman",
)
```

## Parameters

All parameters: [`ts.plot.bars`](../../reference/plot/bars.md), [`ts.plot.radar`](../../reference/plot/radar.md), [`ts.plot.histogram`](../../reference/plot/histogram.md), [`ts.plot.boxplot`](../../reference/plot/boxplot.md), [`ts.plot.ecdf`](../../reference/plot/ecdf.md), [`ts.plot.heatmap`](../../reference/plot/heatmap.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
