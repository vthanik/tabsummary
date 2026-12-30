{{signature}}

## See also

| | |
|---|---|
| [`Result.subgroups`](../subgroups.md) | Repeat a comparison in subgroups |
| [`Result.compare`](../compare.md) | Compare the groups: differences and ratios |
| [`model`](../model.md) | Regression models, with odds ratios, hazard ratios or adjusted means |
| [`plot.dots`](dots.md) | Percents of the groups, with the difference between them |
| [Size of an effect](../../guide/figures/effects.md) | User guide |

## Parameters

`data`
:   The estimates, in one of two forms:

    - A table of this package with estimates: after [`.compare()`](../compare.md) or
      [`.subgroups()`](../subgroups.md), or from [`ts.model`](../model.md). `table.plot()` does the
      same. Rows, numbers and headings come from the table. You can still use `measure`, `line`,
      `favors` and the parameters shared by all figures. The other parameters of this page raise an
      error.
    - A data frame with one row for each estimate. Name its columns in `label`, `estimate`, `low`
      and `high`.

`label`
:   Column with the row labels, such as `Women`. Default: the column `label`, `level` or `group`. If
    a label occurs twice, `heading` or `panels` must tell the rows apart.

`estimate`
:   Column with the estimate, such as the hazard ratio, as a number and not as text. An empty cell
    is shown as `NE` (not estimable). Default: the column `estimate`.

`low`
:   Column with the lower confidence limit. Default: the column `conf_low`.

`high`
:   Column with the upper confidence limit. Default: the column `conf_high`. An estimate outside its
    limits raises an error that names the row.

`heading`
:   Column that groups the rows, for example `heading="part"`. It contains the heading of each row,
    such as `Sex` for the rows `Women` and `Men`. Each new value is shown as a bold heading with its
    rows indented below it. Rows with the same heading must be next to each other, so sort the data by
    this column first. A row with an empty cell has no heading, for example the row with all
    subjects.

`overall`
:   Label of the row with the overall estimate, for example `overall="All patients"`, or a list of
    labels. It is drawn as a diamond with a bold label, other rows as squares. A table with
    `.subgroups()` has its diamond already.

`left_columns`
:   Further columns of your data between the labels and the plot, printed as they are.

    - A dictionary with the column and its heading, for example `{"patients": "Patients"}`.
    - One column, for example `"patients"`, or a list of columns. The heading is the label of the column,
      or its name.

`right_columns`
:   Further columns at the right of the printed estimates, written in the same way, for example `{"p":
    "p-value"}`. Format the values in your data first.

`weight`
:   Column that sets the size of the squares, such as the number of subjects or events:
    `weight="patients"`. Default: squares of equal size. A table with `.subgroups()` uses the number
    of subjects.

`measure`
:   Name of the estimate: `measure="Hazard ratio"`. It labels the axis and the printed numbers.
    Default: the measure of the table, or `Estimate`. The name also sets the axis: with `difference`
    in it, the reference line is at 0. Any other name gives a log axis with the line at 1, so a
    change or a slope also needs `line=0`.

`line`
:   Position of the reference line for no effect: 1 for a ratio, 0 for a difference. Default: 0 if
    `measure` contains `difference`, otherwise 1. With 1, the axis is logarithmic.

`favors`
:   Two labels with arrows below the axis, for the left and the right of the line: `favors=["New
    drug", "Chemotherapy"]` prints `Favors New drug` at the left. Check the direction: a hazard
    ratio of death below 1 favors the new drug, a response ratio below 1 does not.

`decimals`
:   Number of decimals of the printed estimates and limits. Default: 2. A table of this package
    keeps its own format, set with [`.precision()`](../precision.md).

`confidence`
:   Confidence level of your limits, for the heading only: `confidence=0.90` prints `90% CI`.
    Nothing is calculated. For a table of this package, set it when you make the table.

## Examples

`adsl` and `adtte` come from a simulated cancer trial with two treatments.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"SEX": "Sex", "STAGE": "Stage"},
)
```

### From a subgroup table

A table with `.compare()` and `.subgroups()` has the method `.plot()`. Each square is an
estimate, and the line its 95% confidence interval. An interval that includes 1 is compatible
with no difference:

```python
overall = efficacy.survival(
    adtte,
    time={"AVAL": "Overall survival"},
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
)
effect = overall.compare("Chemotherapy", "hazard ratio (ci)")
effect.subgroups(["SEX", "STAGE"]).plot()
```

`ts.plot.forest` creates the same figure from the table. A single column is enough:

```python
ts.plot.forest(effect.subgroups("SEX"))
```

### From a model table

```python
births = pd.read_csv("data/births.csv")
ts.model(
    births,
    kind="logistic",
    event={"low_weight": "yes"},
    predictors={"age": "Age (years)", "smokes": "Smokes", "race": "Race"},
    reference={"smokes": "no", "race": "White"},
    per={"age": 5},
).plot()
```

### From a comparison table

Each comparison has its own panel. The effects here are differences, so the reference line is at
0:

```python
trial = ts.subject_data(
    pd.read_csv("data/adsl.csv"),
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
memory = trial.summary(
    pd.read_csv("data/adqs.csv"),
    {"CHG": "Change in cognitive score"},
    within="AVISIT",
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
).stats("mean (sd)")
memory.compare("Placebo").plot()
```

### Existing results: `label=`, `estimate=`, `low=`, `high=`

For results of another program, pass a data frame with one row for each estimate. Name the
columns with the label, the estimate and its limits:

```python
numbers = pd.DataFrame({
    "part": ["", "Sex", "Sex", "Stage", "Stage"],
    "who": ["All patients", "Women", "Men", "III", "IV"],
    "patients": [160, 84, 76, 60, 100],
    "ratio": [0.42, 0.42, 0.41, 0.42, 0.38],
    "from": [0.25, 0.20, 0.20, 0.14, 0.21],
    "to": [0.70, 0.90, 0.84, 1.23, 0.69],
    "p": ["<0.001", "0.026", "0.015", "0.113", "0.002"],
})
columns = {"label": "who", "estimate": "ratio", "low": "from", "high": "to"}
ts.plot.forest(numbers, **columns)
```

### `measure=`: what the estimate is

```python
ts.plot.forest(numbers, **columns, measure="Hazard ratio")
```

| Name in `measure` | Axis | Line of no effect |
|---|---|---|
| Contains `difference` | Linear | 0 |
| Contains `ratio` | Log | 1 |
| Any other name, or none | Log | 1 |

For a change, a slope or a mean, set [`line=0`](#line-the-line-of-no-effect). The axis is then linear.

### `heading=`: group the rows

```python
columns = {**columns, "heading": "part", "measure": "Hazard ratio"}
ts.plot.forest(numbers, **columns)
```

### `overall=`: the overall estimate

```python
ts.plot.forest(numbers, **columns, overall="All patients")
```

### `left_columns=` and `right_columns=`: more columns

```python
ts.plot.forest(
    numbers,
    **columns,
    left_columns={"patients": "Patients"},
    right_columns={"p": "p value"},
)
```

### `weight=`: the size of the squares

```python
ts.plot.forest(numbers, **columns, weight="patients")
```

### `favors=`: direction labels

The parameter also applies to `.plot()`:

```python
ts.plot.forest(numbers, **columns, favors=["New drug", "Chemotherapy"])
```

### `decimals=`: decimals of the estimates

```python
ts.plot.forest(numbers, **columns, decimals=1)
```

### `line=`: the line of no effect

The reference line is at 1 for a ratio and at 0 for a difference. The figure recognizes the
usual measures. For any other name, set the position:

```python
pressure = pd.DataFrame({
    "visit": ["Week 8", "Week 16", "Week 24"],
    "change": [-3.9, -3.3, -5.4],
    "from": [-8.8, -10.0, -12.3],
    "to": [1.0, 3.4, 1.5],
})
ts.plot.forest(
    pressure,
    label="visit",
    estimate="change",
    low="from",
    high="to",
    measure="Blood pressure against placebo (mmHg)",
    line=0,
    decimals=1,
)
```

### `confidence=`: the confidence level

`confidence` changes only the heading, not your numbers. Two formulations of a drug are considered
equivalent if the whole interval lies between 0.80 and 1.25:

```python
equal = pd.DataFrame({
    "value": ["Cmax", "AUC to the last value", "AUC to infinity"],
    "ratio": [0.96, 1.02, 1.03],
    "from": [0.87, 0.95, 0.96],
    "to": [1.06, 1.10, 1.11],
})
ts.plot.forest(
    equal,
    label="value",
    estimate="ratio",
    low="from",
    high="to",
    measure="Ratio of geometric means",
    confidence=0.90,
    x_lines=[0.80, 1.25],
    x_axis={"ticks": [0.8, 1, 1.25], "min": 0.7, "max": 1.4},
)
```

### `x_axis=`: clip long intervals

An arrow shows that the interval continues beyond the axis:

```python
effect.subgroups(["SEX", "STAGE", "ECOG"]).plot(
    x_axis={"min": 0.2, "max": 1.5, "ticks": [0.25, 0.5, 1]}
)
```

### Missing and infinite numbers

A small subgroup often has no estimate or no upper limit:

```python
few = pd.DataFrame({
    "who": ["All patients", "Women", "Men", "Other"],
    "ratio": [0.60, 0.50, 0.80, None],
    "from": [0.40, 0.20, None, None],
    "to": [0.90, float("inf"), None, None],
})
ts.plot.forest(
    few,
    label="who",
    estimate="ratio",
    low="from",
    high="to",
    measure="Hazard ratio",
    colors={"Women": "#c8553d"},
)
```

| Number | Plot | Text |
|---|---|---|
| Both limits are empty | Square without a line | `0.80 (NE, NE)` |
| Upper limit is infinite | Line with an arrow at the end of the axis | `0.50 (0.20, ∞)` |
| Estimate is empty | Nothing | `NE` |
| Estimate is outside the axis | Arrow at the edge | The estimate, and a note |

`NE` means not estimable. The names in `colors` are the labels of the rows.

### `panels=`: two estimates side by side

```python
both = pd.DataFrame({
    "result": ["Overall survival"] * 3 + ["Time without growth of the tumor"] * 3,
    "who": ["All patients", "Women", "Men"] * 2,
    "ratio": [0.42, 0.42, 0.41, 0.48, 0.46, 0.52],
    "from": [0.25, 0.20, 0.20, 0.33, 0.28, 0.30],
    "to": [0.70, 0.90, 0.84, 0.69, 0.77, 0.88],
})
ts.plot.forest(
    both,
    label="who",
    estimate="ratio",
    low="from",
    high="to",
    measure="Hazard ratio",
    panels="result",
)
```

### Errors

A table without a comparison:

```{.python .error}
ts.plot.forest(efficacy.summary("AGE"))
```

The estimate must lie between its limits. Here, two columns are swapped:

```{.python .error}
ts.plot.forest(numbers, label="who", estimate="ratio", low="to", high="from")
```
