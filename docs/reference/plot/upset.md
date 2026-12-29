{{signature}}

## See also

| | |
|---|---|
| [`plot.venn`](venn.md) | Circles for two or three sets |
| [`plot.heatmap`](heatmap.md) | How often each adverse event is, in each group |
| [`plot.missing`](missing.md) | The same idea for values that are missing |
| [Flow, sets and gaps](../../guide/figures/flow.md) | The guide to it |

## Parameters

`data`
:   The table, from pandas or Polars. It has one row for each patient, or several rows, such as one
    for each adverse event. With several rows, write `id=`, so that each patient is counted once.

`sets`
:   What the sets are. There are three ways to write it.

    - One column whose values are the sets: `sets="AEDECOD"`. A patient has several rows, one for
      each value, so you need `id=`. Choose some of the values with `levels=`, or the figure takes
      all.
    - A list of columns with yes and no: `sets=["smokes", "low_weight"]`. The columns may hold yes
      and no, Y and N, True and False, or 1 and 0. An empty cell counts as no, and a note says so.
    - A dictionary. Your text stands first, then the condition:
      `sets={"Itching": {"AEDECOD": "Pruritus"}}`. A patient is in the set if at least one row fits.

    What you can write as a condition in the dictionary:

    - One value, `{"AESER": "Y"}`, or one of several, `{"AEDECOD": ["Rash", "Pruritus"]}`.
    - A rule for numbers: `{"AGE": ">=80"}`. With `ts.subject_data`, columns of the patients work
      too.
    - Rows of another table: `{"data": adcm, "where": {"CMDECOD": "Acetylsalicylic acid"}}`. Add
      `"id"` if the patient has another column name there.

    You need 2 to 40 sets. With one column, the largest set stands first. With a list, a dictionary
    or `levels=`, your own order is used.

`most`
:   How many combinations get a bar, from 1 to 60. The largest ones are kept, and a note counts the
    others with their patients: `most=6`.

## Examples

A set is a group of patients who have something in common, such as an adverse event. `adsl`, `adae`
and `adcm` are the patients, adverse events and medicines of a public CDISC study. `births` has one
row for each of 189 mothers.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adcm = pd.read_csv("data/adcm.csv")
births = pd.read_csv("data/births.csv")
everybody = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})
```

### `sets=`: a column whose values are the sets

A patient has several rows, one for each adverse event. `levels=` chooses some of them. Each column
of the figure is one combination, with a dot for each adverse event in it. The bar above counts the
patients who had exactly this combination.

```python
events = ["Pruritus", "Erythema", "Rash", "Dizziness"]
everybody.plot.upset(
    adae, sets="AEDECOD", where={"TRTEMFL": "Y"}, levels={"AEDECOD": events}
)
```

### `sets=`: a condition for each set

Your text stands first, and the condition second. A list means "one of these":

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

A condition can also be about the patients, or about another table. `"data"` names the table, and
`"where"` its rows:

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

### `sets=`: conditions with one row for each person

The same conditions work in a table with one row for each person:

```python
risks = {
    "Smokes": {"smokes": "yes"},
    "Below 20 years": {"age": "<20"},
    "Below 50 kg": {"mother_weight": "<110"},
    "Baby below 2.5 kg": {"low_weight": "yes"},
}
ts.plot.upset(births, risks, id="mother")
```

### `sets=`: columns with yes and no

True and false work too:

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

### `most=`: only the largest combinations

Without it there are at most 20. A note counts the others:

```python
everybody.plot.upset(adae, sets, where={"TRTEMFL": "Y"}, most=6)
```

### `by=`, `colors=`: the groups in each bar

The groups have different sizes, and the legend says how large they are:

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

The text and the marks of the axis, and the width and height in inches:

```python
ts.plot.upset(
    births,
    risks,
    id="mother",
    y_axis={"label": "Mothers", "ticks": "every 10"},
    size=(6, 3),
)
```

[All words that figures share](index.md#words-of-all-figures)

### The numbers of the bars

"Only Smokes" are the mothers with this one risk and no other:

```python
figure = ts.plot.upset(births, risks, id="mother")
figure.numbers.head(5)
```

### When something is wrong

One set cannot overlap with anything:

```{.python .error}
ts.plot.upset(births, {"Smokes": {"smokes": "yes"}}, id="mother")
```

With one row for each mother, the values of one column never overlap:

```{.python .error}
ts.plot.upset(births, "race")
```
