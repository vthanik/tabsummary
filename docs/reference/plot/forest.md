{{signature}}

## See also

| | |
|---|---|
| [`Result.subgroups`](../subgroups.md) | The effect in each group of patients, as a table |
| [`Result.compare`](../compare.md) | The comparison behind the figure |
| [`model`](../model.md) | A model, with its estimates |
| [`plot.dots`](dots.md) | The same idea for adverse events |
| [How large is the difference?](../../guide/figures/effects.md) | The guide to it |

## Parameters

`data`
:   What is drawn. There are two ways:

    - A table of this package that has estimates: after [`.compare()`](../compare.md), after
      [`.subgroups()`](../subgroups.md), or from [`ts.model`](../model.md). `table.plot()` does the
      same. The rows, the numbers beside them and the heading come from the table. You can still
      write `measure=`, `line=`, `favors=` and the words of all figures. The other parameters on this
      page are for the second way, and with a finished table they stop with a message.
    - Your own table of finished numbers, with one row for each estimate. Then name its columns with
      `label=`, `estimate=`, `low=` and `high=`.

`label`
:   The column with the name of each row, such as "Women". It stands at the left. You can leave it
    out if the column is called `label`, `level` or `group`.

    Two rows with the same name need `heading=` or `panels=`, which tell them apart.

`estimate`
:   The column with the estimate, for example the hazard ratio. It must be a number, not a text such
    as "0.42 (0.25, 0.70)". An empty cell prints "NE" (not estimable) and draws nothing. You can
    leave it out if the column is called `estimate`.

`low`
:   The column with the lower end of the interval. You can leave it out if the column is called
    `conf_low`.

`high`
:   The column with the upper end of the interval. You can leave it out if the column is called
    `conf_high`. The estimate must lie between the two ends, or a message names the row.

`heading`
:   A column with the part that a row belongs to, such as "Sex" for "Women" and "Men":
    `heading="part"`. Each new value becomes a bold line, and its rows stand below it, a little to
    the right. A row with an empty cell gets no heading. That is right for the row with all
    patients.

`overall`
:   The name of the row with all patients: `overall="All patients"`. It gets a diamond and a bold
    name. All other rows have a square. For several such rows write a list. A table with
    `.subgroups()` has its diamond already.

`left_columns`
:   More columns of your table between the names and the plot.

    - A dictionary: `{"patients": "Patients"}`. The column stands first, then your heading.
    - A list, `["patients"]`, or one name: the heading is the label of the column, or its name.

    The cells print as they are in your data.

`right_columns`
:   More columns at the right of the printed estimates, written in the same way: `{"p": "p value"}`.
    Round the numbers in your table before.

`weight`
:   A column with an amount, such as the number of patients or of events: `weight="patients"`. A row
    with a larger amount gets a larger square, so the eye goes to the estimates that are based on
    more data. If you leave it out, all squares have the same size. A table with `.subgroups()`
    takes its number of patients.

`measure`
:   What the estimates are, as a text: `measure="Hazard ratio"`. It stands under the axis and above
    the printed numbers. If you leave it out, it says "Estimate", or the name that your table knows.

    The word also sets the axis. A text with "difference" puts the line at 0. A text with "ratio"
    puts it at 1 on a log axis.

`line`
:   Where the vertical line stands: the value that means "no effect". This is 1 for a ratio, because
    one group divided by the same is 1. It is 0 for a difference.

    If you leave it out, it is 1, or 0 if `measure=` contains "difference". So write `line=0` if you
    call a difference something else. With 1 the axis is a log axis, where 0.5 and 2 are equally far
    from 1.

`favors`
:   Two texts under the axis with arrows, for the left and the right side of the line:
    `favors=["New drug", "Chemotherapy"]` prints "Favors New drug" at the left. Think about what a
    small number means. A hazard ratio of death below 1 is good for the new drug. For a ratio of
    patients who got better, it is the other way round.

`decimals`
:   With how many decimals the estimates and limits print at the right. You get 2. It changes the
    text and not the picture. A table of this package prints as the table does: change it there,
    with [`.precision()`](../precision.md).

`confidence`
:   Which interval your limits are, for the heading: `confidence=0.90` prints "90% CI". Nothing is
    calculated, your limits stay as they are. For a table of this package write it when you make the
    table.

## Examples

`adsl` and `adtte` come from a cancer trial with two treatments. Its patients are made up.

```python
import pandas as pd
import tabular_summary as ts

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

### From a table: subgroups

A table with `.compare()` and `.subgroups()` draws itself with `.plot()`. Each square is an
estimate, and its line is the 95% interval. A line that crosses 1 also fits "no difference":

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

`ts.plot.forest` with the table does the same. One column is enough:

```python
ts.plot.forest(effect.subgroups("SEX"))
```

### From a table: a model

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

### From a table: groups against placebo

Each group gets its own small figure. Here the numbers are differences, so the line stands at 0:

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
    {"CHG": "Change of the memory score"},
    within="AVISIT",
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
).stats("mean (sd)")
memory.compare("Placebo").plot()
```

### Finished numbers: `label=`, `estimate=`, `low=`, `high=`

If the numbers come from another program, give a table with one row for each estimate. Name the
columns with the name, the estimate and its two limits:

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

### `heading=`: the parts of the table

```python
columns = {**columns, "heading": "part", "measure": "Hazard ratio"}
ts.plot.forest(numbers, **columns)
```

### `overall=`: a diamond for all patients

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

### `weight=`: a larger square for more patients

```python
ts.plot.forest(numbers, **columns, weight="patients")
```

### `favors=`: what left and right mean

It works for a table with `.plot()` too:

```python
ts.plot.forest(numbers, **columns, favors=["New drug", "Chemotherapy"])
```

### `decimals=`: the printed estimates

```python
ts.plot.forest(numbers, **columns, decimals=1)
```

### `line=`: where there is no effect

A ratio of 1 means no effect, and a difference of 0. The figure reads this from `measure=`. For
another name of a difference, say it yourself:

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

### `confidence=`: what your limits are

Your numbers do not change. Only the heading says 90%. Two forms of a drug count as equal if the
whole interval lies between 0.80 and 1.25:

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

### `x_axis=`: cut a very long interval

An arrow says that the interval goes on:

```python
effect.subgroups(["SEX", "STAGE", "ECOG"]).plot(
    x_axis={"min": 0.2, "max": 1.5, "ticks": [0.25, 0.5, 1]}
)
```

### `panels=`: two results side by side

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

### When something is wrong

A table without a comparison has nothing to draw:

```{.python .error}
ts.plot.forest(efficacy.summary("AGE"))
```

An estimate must lie between its limits. Often two columns are mixed up:

```{.python .error}
ts.plot.forest(numbers, label="who", estimate="ratio", low="to", high="from")
```
