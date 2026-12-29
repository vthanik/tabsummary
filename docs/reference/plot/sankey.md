{{signature}}

## See also

| | |
|---|---|
| [`crosstab`](../crosstab.md) | The same for two visits, as a table |
| [`plot.bars`](bars.md) | How many patients are in each category, without the moves |
| [`plot.flow`](flow.md) | The stages of a whole trial |
| [Flow, sets and gaps](../../guide/figures/flow.md) | The guide to it |

## Parameters

`data`
:   The table with the categories, from pandas or Polars. It has one row for each patient and visit,
    or one row for each patient with a column for each visit. `id=` names the patient.

`value`
:   The category of each patient, which can change from visit to visit. There are two forms:

    - One column, `value="AVALC"`, if each visit has its own row. Then you also need `time=`.
    - A list of 2 to 8 columns, `value=["BNRIND", "ANRIND"]`, if each patient has one row. They
      stand from left to right in your order. The label of a column is the heading of its bars.

    There can be at most 10 categories. Join some with `levels=` if you
    have more. A patient can have only one category at a visit. Who has none is "Missing".

`time`
:   The column with the visit, `time="AVISIT"`. It belongs to the first form of `value=` only.

    The visits stand from left to right, and each one is a column of bars. The figure can hold 2 to
    8 visits. Choose them, their order and their names with `levels=`:
    `levels={"MONTH": {"Month 2": 2, "Month 6": 6}}`.

## Examples

`tumors` has one row for each patient and scan of a made-up cancer trial. `AVALC` says how the tumor
did: CR is a complete response (the tumor is gone), PR a partial response, SD a stable disease, and
PD a tumor that grows. `adlb` holds the laboratory values of a public CDISC study.

```python
import pandas as pd
import tabular_summary as ts

cancer = pd.read_csv("data/cancer_adsl.csv")
tumors = pd.read_csv("data/cancer_adtr.csv")
adlb = pd.read_csv("data/adlb.csv")
```

### `value=`, `time=`: one row for each visit

Name the column with the category, and the column with the visit. `levels=` chooses the visits. A
bar is a category at a visit, and a band shows the patients who go from one category to the next.
Who has no scan at a visit is "Missing", so every visit has the same total.

```python
visits = {"MONTH": {"Month 2": 2, "Month 6": 6, "Month 12": 12}}
ts.plot.sankey(tumors, value="AVALC", id="USUBJID", time="MONTH", levels=visits)
```

### `value=`: a list of columns, one row for each patient

`BNRIND` is low, normal or high at baseline, and `ANRIND` is the same at the visit of the row. Here
`where=` keeps one row for each patient. `labels=` names the visits, and the order in `levels=` is
used for both columns:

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

### `by=`: a small figure for each group

The full height is then 100% of each group:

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

With `ts.subject_data`, the patients without any scan are there too, as "Missing":

```python
patients = ts.subject_data(
    cancer, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)
patients.plot.sankey(
    tumors, "AVALC", time="MONTH", levels={"MONTH": {"Month 2": 2, "Month 8": 8}}
)
```

### `levels=`, `labels=`: order, names and joined categories

The new name stands first. A list joins several values. A text in `labels=` for the category is the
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

"Missing" can have a color too:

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

### `size=`: higher, for more visits

Up to eight visits can be read. Width and height are in inches:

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

[All words that figures share](index.md#words-of-all-figures)

### The numbers of the bars and bands

`percent` is the share of the patients who were in the category before:

```python
figure = ts.plot.sankey(tumors, "AVALC", id="USUBJID", time="MONTH", levels=visits)
figure.numbers.query("part == 'band' and subjects > 0").head(5)
```

### When something is wrong

One column has several values for each patient. The figure must know when they were measured:

```{.python .error}
ts.plot.sankey(tumors, "AVALC", id="USUBJID")
```

A patient can have only one category at a visit. Here two laboratory tests are mixed:

```{.python .error}
ts.plot.sankey(
    adlb,
    "ANRIND",
    id="USUBJID",
    time="AVISIT",
    where={"PARAMCD": ["CREAT", "ALT"]},
)
```
