{{signature}}

## See also

| | |
|---|---|
| [`crosstab`](../crosstab.md) | Table of two categories, such as a laboratory shift |
| [`plot.bars`](bars.md) | Percent of subjects in each category, as bars |
| [`plot.flow`](flow.md) | Flow chart of the subjects in a trial |
| [Patient flow, overlap and missing data](../../guide/figures/flow.md) | User guide |

## Parameters

`data`
:   Data frame with the categories: one row for each subject and visit, or one row for each subject
    with a column for each visit.

`value`
:   Category of the subject, which can change between visits. At most 10 categories are possible;
    combine some with `levels` if there are more. A subject without a category is shown as
    `Missing`.

    - One column, if each visit has its own row, for example `value="AVALC"`. Requires `time`.
    - A list of 2 to 8 columns, one for each visit, from left to right, for example `value=["BNRIND",
      "ANRIND"]`.

`time`
:   Column with the visit, if `value` is one column, for example `time="MONTH"`. The figure shows 2 to 8
    visits. Set the selection, order and names in `levels`, for example `levels={"MONTH": {"Month 2":
    2, "Month 6": 6}}`.

## Examples

`tumors` has one row for each subject and scan of a simulated cancer trial. `AVALC` is the
response: CR is a complete response, PR a partial response, SD stable disease, and PD
progressive disease. `adlb` contains the laboratory values of a public CDISC study.

```python
import pandas as pd
import tabsummary as ts

cancer = pd.read_csv("data/cancer_adsl.csv")
tumors = pd.read_csv("data/cancer_adtr.csv")
adlb = pd.read_csv("data/adlb.csv")
```

### `value=`, `time=`: data with one row for each visit

Set the column with the category and the column with the visit. `levels` selects the visits. A bar is
a category at a visit. A band shows the subjects who go from this category to the same or another one
at the next visit. Subjects without a scan at a visit are shown as `Missing`, so all visits have the
same total.

```python
visits = {"MONTH": {"Month 2": 2, "Month 6": 6, "Month 12": 12}}
ts.plot.sankey(tumors, value="AVALC", id="USUBJID", time="MONTH", levels=visits)
```

### `value=`: data with one row for each subject

`BNRIND` is the category at baseline (low, normal or high), and `ANRIND` the one at the visit of
the row. `where` keeps one row for each subject. `labels` sets the names of the visits, and the
order in `levels` applies to both columns:

```python
ts.plot.sankey(
    adlb,
    value=["BNRIND", "ANRIND"],
    id="USUBJID",
    where={"PARAMCD": "CREAT", "AVISIT": "Week 8"},
    labels={"BNRIND": "Baseline", "ANRIND": "Week 8"},
    levels={"BNRIND": {"High": "HIGH", "Normal": "NORMAL", "Low": "LOW"}},
)
```

### `by=`: one panel for each group

The full height is 100% of each group:

```python
ts.plot.sankey(
    tumors,
    "AVALC",
    id="USUBJID",
    by="TRT01P",
    time="MONTH",
    levels={
        "TRT01P": ["Chemotherapy", "New drug"],
        "MONTH": {"Month 2": 2, "Month 8": 8},
    },
)
```

With `ts.subject_data`, subjects without any scan are included as `Missing`:

```python
patients = ts.subject_data(
    cancer, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)
patients.plot.sankey(
    tumors, "AVALC", time="MONTH", levels={"MONTH": {"Month 2": 2, "Month 8": 8}}
)
```

### `levels=`, `labels=`: order, names and combined categories

The key is the new name. A list combines several values. The label of the category column is the
title of the legend:

```python
patients.plot.sankey(
    tumors,
    "AVALC",
    time="MONTH",
    levels={
        "MONTH": {"Month 2": 2, "Month 8": 8},
        "AVALC": {"Response": ["CR", "PR"], "Stable": "SD", "Growing": "PD"},
    },
    labels={"AVALC": "State of the tumor"},
)
```

### `colors=`, `legend=`

`Missing` can have a color too:

```python
ts.plot.sankey(
    tumors,
    "AVALC",
    id="USUBJID",
    time="MONTH",
    levels=visits,
    colors={
        "CR": "#1b7f5a",
        "PR": "#8fcfb0",
        "SD": "#f2c14e",
        "PD": "#c8553d",
        "Missing": "#dddddd",
    },
    legend="right",
)
```

### `size=`: a taller figure

Up to eight visits are readable. Width and height are in inches:

```python
ts.plot.sankey(
    tumors,
    "AVALC",
    id="USUBJID",
    time="MONTH",
    levels={"MONTH": {f"Month {m}": m for m in (2, 4, 6, 8, 10, 12)}},
    size=(7.2, 4.5),
)
```

[Shared parameters of all figures](index.md#shared-parameters)

### Get the numbers

For a band, the column `percent` is the percent of the subjects in the previous category:

```python
figure = ts.plot.sankey(tumors, "AVALC", id="USUBJID", time="MONTH", levels=visits)
figure.numbers.query("part == 'band' and subjects > 0").head(5)
```

### Errors

A single column with several values for each subject requires the time:

```{.python .error}
ts.plot.sankey(tumors, "AVALC", id="USUBJID")
```

A subject can have only one category at a visit. Here, two laboratory tests are mixed:

```{.python .error}
ts.plot.sankey(
    adlb,
    "ANRIND",
    id="USUBJID",
    time="AVISIT",
    where={"PARAMCD": ["CREAT", "ALT"]},
)
```
