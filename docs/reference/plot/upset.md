{{signature}}

## See also

| | |
|---|---|
| [`plot.venn`](venn.md) | Overlap of two or three sets |
| [`plot.heatmap`](heatmap.md) | Percents, means or correlations as colors |
| [`plot.missing`](missing.md) | Pattern of the missing values |
| [Patient flow, overlap and missing data](../../guide/figures/flow.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject, or several, such as one for each adverse event. With
    several rows, `id` is required. Without it, each row counts as one subject, and sets from
    different rows never overlap.

`sets`
:   The sets, from 2 to 40.

    - A column whose values are the sets, for example `sets="AEDECOD"`, the name of the adverse event.
      Each value of a subject has its own row. Requires `id`. The largest set comes first. Select
      values with `levels`.
    - A list of columns, for example `sets=["smokes", "low_weight"]`. They contain yes and no, Y and N,
      True and False, or 1 and 0. An empty cell counts as no, and a note says so.
    - A dictionary with a name and a condition for each set, for example `sets={"Itching": {"AEDECOD":
      "Pruritus"}, "Rash": {"AEDECOD": "Rash"}}`. A subject belongs to the set if at least one row
      meets the condition.

    Conditions are written as in `where`, for example `{"AEDECOD": ["Rash", "Pruritus"]}` or
    `{"AGE": ">=80"}`. They can also refer to another data frame, for example the one with the
    medications: `{"data": adcm, "where": {"CMDECOD": "Acetylsalicylic acid"}}`. Add `"id"` if its
    subject column has another name. With a list, a dictionary or `levels`, the sets keep your
    order.

`most`
:   Number of combinations to show, from 1 to 60, the largest first: `most=6`. Default: 20. A
    note counts the others and their subjects.

## Examples

A set is a group of subjects with a common property, such as an adverse event. `adsl`, `adae`
and `adcm` contain the subjects, adverse events and medications of a public CDISC study. `births`
has one row for each of 189 mothers.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adcm = pd.read_csv("data/adcm.csv")
births = pd.read_csv("data/births.csv")
everybody = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})
```

### `sets=`: a column whose values are the sets

A subject has one row for each adverse event. `levels` selects some of the events. Each column
of the figure is a combination, with a dot for each event in it. The bar above is the number of
subjects with exactly this combination.

```python
events = ["Pruritus", "Erythema", "Rash", "Dizziness"]
everybody.plot.upset(
    adae,
    sets="AEDECOD",
    where={"TRTEMFL": "Y"},
    levels={"AEDECOD": events},
    labels={"AEDECOD": "Adverse event"},
)
```

### `sets=`: a condition for each set

The key is the name of the set, and the value its condition. A list selects any of its values:

```python
sets = {
    "Itching": {"AEDECOD": ["Pruritus", "Application site pruritus"]},
    "Redness": {"AEDECOD": ["Erythema", "Application site erythema"]},
    "Rash": {"AEDECOD": "Rash"},
    "Dizziness": {"AEDECOD": "Dizziness"},
    "Nausea": {"AEDECOD": "Nausea"},
}
everybody.plot.upset(adae, sets, where={"TRTEMFL": "Y"})
```

A condition can also apply to the subjects or to another data frame. `"data"` is the data frame,
and `"where"` selects its rows:

```python
everybody.plot.upset(
    adae,
    {
        "Itching": {"AEDECOD": ["Pruritus", "Application site pruritus"]},
        "Dizziness": {"AEDECOD": "Dizziness"},
        "80 years or older": {"AGE": ">=80"},
        "Took aspirin": {"data": adcm, "where": {"CMDECOD": "Acetylsalicylic acid"}},
    },
    where={"TRTEMFL": "Y"},
)
```

### `sets=`: conditions on one row for each subject

The same conditions work in a data frame with one row for each subject:

```python
risks = {
    "Smokes": {"smokes": "yes"},
    "Below 20 years": {"age": "<20"},
    "Below 50 kg": {"mother_weight": "<110"},
    "Baby below 2.5 kg": {"low_weight": "yes"},
}
ts.plot.upset(births, risks, id="mother")
```

### `sets=`: yes/no columns

Columns with true and false work too:

```python
births["young"] = births["age"] < 20
births["light"] = births["mother_weight"] < 110
ts.plot.upset(
    births,
    ["smokes", "young", "light", "low_weight"],
    id="mother",
    labels={
        "smokes": "Smokes",
        "young": "Below 20 years",
        "light": "Below 50 kg",
        "low_weight": "Baby below 2.5 kg",
    },
)
```

### `most=`: the largest combinations

By default, at most 20 combinations are shown. A note counts the others:

```python
everybody.plot.upset(adae, sets, where={"TRTEMFL": "Y"}, most=6)
```

### `by=`, `colors=`: split the bars by group

The groups have different sizes, which are shown in the legend:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
safety.plot.upset(
    adae,
    sets,
    where={"TRTEMFL": "Y"},
    most=10,
    colors={"Placebo": "#c9ced6", "Low Dose": "#f2b04e", "High Dose": "#a3123a"},
)
```

### `y_axis=`, `size=`

The label and tick marks of the axis, and the width and height in inches. `"max"` cuts longer bars,
and a note counts them:

```python
ts.plot.upset(
    births,
    risks,
    id="mother",
    y_axis={"label": "Mothers", "ticks": "every 10"},
    size=(6, 3),
)
```

[Shared parameters of all figures](index.md#shared-parameters)

### Get the numbers

The row `Only Smokes` is the number of mothers with this risk and no other:

```python
figure = ts.plot.upset(births, risks, id="mother")
figure.numbers.head(5)
```

### Errors

The figure requires at least two sets:

```{.python .error}
ts.plot.upset(births, {"Smokes": {"smokes": "yes"}}, id="mother")
```

With one row for each mother, the values of a single column cannot overlap:

```{.python .error}
ts.plot.upset(births, "race")
```
