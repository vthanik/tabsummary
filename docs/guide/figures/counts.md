# Counts and shapes

How many people are in each category, and how the values of a group are spread.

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

## Bars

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

`stack=True` puts the parts of each group into one bar, up to 100%:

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

A column in `stack=` colors each bar. Each patient counts once, at the worst severity:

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

## Histogram

How many patients are how old? Each bar covers five years:

```python
safety.plot.histogram(adsl, "AGE", width=5, curve="normal", labels={"AGE": "Age (years)"})
```

`curve="kernel"` draws a smooth line through the values and assumes no shape.

## Box plots

Half of the patients are inside the box, and the line in it is the median:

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

The lines end at the last value within 1.5 times the length of the box. `whiskers="min, max"` or
`whiskers="p5, p95"` changes that.

## The whole distribution

Choose a change on the lower axis. The height of the curve is the percent of patients with this change
or a lower one.

```python
safety.plot.ecdf(
    advs,
    "CHG",
    where={"PARAMCD": "SYSBP", "AVISIT": "Week 24"},
    x_lines={-10: "10 mmHg lower"},
    x_axis={"label": "Change of the systolic blood pressure (mmHg)"},
)
```

## Heat map

A stronger color means a larger percent of the group:

```python
safety.plot.heatmap(
    adae,
    "AEBODSYS",
    where={"TRTEMFL": "Y"},
    at_least="10%",
    labels={"AEBODSYS": "Class"},
)
```

A list of columns shows how strongly they go together:

```python
liver = pd.read_csv("data/liver.csv")
ts.plot.heatmap(
    liver,
    ["bilirubin", "albumin", "cholesterol", "copper", "platelets"],
    method="spearman",
)
```

## Parameters

Every parameter with its default: [`ts.plot.bars`](../../reference/plot/bars.md), [`ts.plot.histogram`](../../reference/plot/histogram.md), [`ts.plot.boxplot`](../../reference/plot/boxplot.md), [`ts.plot.ecdf`](../../reference/plot/ecdf.md), [`ts.plot.heatmap`](../../reference/plot/heatmap.md). Colors, axes and lines are the same in
all figures: [Figures](../figures.md#change-anything).
