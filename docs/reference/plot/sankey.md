{{signature}}

## See also

| | |
|---|---|
| [Cross tables and shift tables](../../guide/shift.md) | Two categories as a table, such as a laboratory shift |
| [`plot.bars`](bars.md) | Percent of subjects in each category, as bars |
| [`plot.flow`](flow.md) | Flow chart of the subjects in a trial |
| [Change a figure](../figure.md) | Legend, colors, texts and size: a method for each part |
| [Patient flow, overlap and missing data](../../guide/figures/flow.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with the categories: one row for each subject and visit, or one row for each subject
    with a variable for each visit.

`value`
:   Category of the subject, which can change between visits. At most 10 categories are possible;
    combine some with `levels` if there are more. A subject without a category is shown as
    `Missing`.

    - One variable, if each visit has its own row, for example `value="AVALC"`. Requires `x`.
    - A list of 2 to 8 variables, one for each visit, from left to right, for example `value=["BNRIND",
      "ANRIND"]`.

`x`
:   Variable with the visit, if `value` is one variable, for example `x="MONTH"`. The figure shows 2 to 8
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

### `value=` and `x=`: data with one row for each visit

Set the variable with the category and the variable with the visit. `levels` selects the visits. A bar is
a category at a visit. A band shows the subjects who go from this category to the same or another one
at the next visit. Subjects without a scan at a visit are shown as `Missing`, so all visits have the
same total.

```python
visits = {"MONTH": {"Month 2": 2, "Month 6": 6, "Month 12": 12}}
response = ts.plot.sankey(
    tumors, value="AVALC", x="MONTH", id="USUBJID", levels=visits
)
response
```

### `value=`: data with one row for each subject

`BNRIND` is the category at baseline (low, normal or high), and `ANRIND` the one at the visit of
the row. `where` keeps one row for each subject. `labels` sets the names of the visits, and the
order in `levels` applies to both variables. `value` is the second parameter, so its name can be left out, as in
the next examples:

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

### `by=`: one plot for each group

With `ts.subject_data`, subjects without any scan are included as `Missing`. The full height is 100%
of each group:

```python
patients = ts.subject_data(
    cancer, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)
groups = patients.plot.sankey(
    tumors, "AVALC", x="MONTH", levels={"MONTH": {"Month 2": 2, "Month 8": 8}}
)
groups
```

`.layout(columns=1)` puts the plots below each other, so that the bands are longer:

```python
groups.layout(columns=1)
```

### `total=`: a plot for all subjects

```python
ts.plot.sankey(
    tumors,
    "AVALC",
    id="USUBJID",
    by="TRT01P",
    x="MONTH",
    levels={"MONTH": {"Month 2": 2, "Month 6": 6}},
    total="All patients",
)
```

`levels` combines some of the groups, for example `"Any dose": ["Low dose", "High dose"]`.

### `levels=`: order, names and combined categories

The key is the new name. A list combines several values:

```python
patients.plot.sankey(
    tumors,
    "AVALC",
    x="MONTH",
    levels={
        "MONTH": {"Month 2": 2, "Month 8": 8},
        "AVALC": {"Response": ["CR", "PR"], "Stable": "SD", "Growing": "PD"},
    },
)
```

### `labels=`: label the variables

The label of the category variable is the title of the legend:

```python
patients.plot.sankey(
    tumors,
    "AVALC",
    x="MONTH",
    levels={"MONTH": {"Month 2": 2, "Month 8": 8}},
    labels={"AVALC": "State of the tumor"},
)
```

### `.data_labels("n (%)")`: numbers and percents

The percent in a bar is of all subjects, and the percent in a band is of the bar at its left:

```python
response.data_labels("n (%)", format=".0f")
```

### Change the colors

A category is a group, also `Missing`. Its bars and bands change together:

```python
(
    response.group("CR", color="#1b7f5a")
    .group("PR", color="#8fcfb0")
    .group("SD", color="#f2c14e")
    .group("Missing", color="#dddddd")
    .bands(alpha=0.35)
)
```

### Change the legend

Without a setting, the legend stands below the plot. `.legend()` changes its place and its title:

```python
response.legend("top", title="Best response so far")
```

Each name beside its last bar, if all have room there:

```python
response.legend("lines")
```

### Change the size

Up to eight visits are readable. In a taller figure, more bands have room for their number:

```python
ts.plot.sankey(
    tumors,
    "AVALC",
    id="USUBJID",
    x="MONTH",
    levels={"MONTH": {f"Month {m}": m for m in (2, 4, 6, 8, 10, 12)}},
).layout(height=6)
```

### Get the numbers

For a band, the column `percent` is the percent of the subjects in the previous category:

```python
response.numbers.query("part == 'band' and subjects > 0").head(5)
```

### Errors

A single variable with several values for each subject requires the visit:

```{.python .error}
ts.plot.sankey(tumors, "AVALC", id="USUBJID")
```

A subject can have only one category at a visit. Here, two laboratory tests are mixed:

```{.python .error}
ts.plot.sankey(
    adlb,
    "ANRIND",
    id="USUBJID",
    x="AVISIT",
    where={"PARAMCD": ["CREAT", "ALT"]},
)
```

The figure has no axes, so the legend stands outside:

```{.python .error}
response.legend("upper right")
```
