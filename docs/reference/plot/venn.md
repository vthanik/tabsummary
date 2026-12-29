{{signature}}

## See also

| | |
|---|---|
| [`plot.upset`](upset.md) | The same for four sets or more |
| [`crosstab`](../crosstab.md) | Two columns against each other, as a table |
| [Flow, sets and gaps](../../guide/figures/flow.md) | The guide to it |

## Parameters

`data`
:   The table, from pandas or Polars. It has one row for each patient, or several rows, such as one
    for each adverse event. With several rows, write `id=`, so that each patient is counted once.

    Patients in none of the sets are counted too. If your table holds only patients with an event,
    the others are unknown. [`ts.subject_data`](../subject_data.md) knows them.

`sets`
:   What the sets are. There are three ways to write it.

    - One column whose values are the sets: `sets="AEDECOD"`. A patient has several rows, one for
      each value, so you need `id=`. Choose two or three values with `levels=`.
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

    You need two or three sets. For more, use [`ts.plot.upset`](upset.md).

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
```

### `sets=`: columns with yes and no

One row for each person, and a column for each set:

```python
ts.plot.venn(
    births,
    sets=["smokes", "low_weight"],
    id="mother",
    labels={"smokes": "Mother smokes", "low_weight": "Baby below 2.5 kg"},
)
```

### `sets=`: a column whose values are the sets

A patient has several rows, one for each adverse event. `levels=` chooses two or three of them:

```python
ts.plot.venn(
    adae,
    "AEDECOD",
    id="USUBJID",
    where={"TRTEMFL": "Y"},
    levels={"AEDECOD": ["Pruritus", "Erythema"]},
)
```

`adae` holds only patients with an adverse event. `ts.subject_data` knows all patients, so those
without one are counted below the circles too:

```python
everybody = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})
everybody.plot.venn(
    adae,
    "AEDECOD",
    where={"TRTEMFL": "Y"},
    levels={"AEDECOD": ["Pruritus", "Erythema", "Rash"]},
)
```

### `sets=`: a condition for each set

Your text stands first, and the condition second. A list means "one of these":

```python
itching = {"AEDECOD": ["Pruritus", "Application site pruritus"]}
redness = {"AEDECOD": ["Erythema", "Application site erythema"]}
everybody.plot.venn(
    adae, {"Itching": itching, "Redness": redness}, where={"TRTEMFL": "Y"}
)
```

A condition can also be about the patients themselves, such as their age:

```python
everybody.plot.venn(
    adae,
    {"Itching": itching, "Redness": redness, "80 years or older": {"AGE": ">=80"}},
    where={"TRTEMFL": "Y"},
)
```

### `sets=`: from another table

`"data"` names the table, and `"where"` its rows. How many patients with dizziness took aspirin?

```python
everybody.plot.venn(
    adae,
    {
        "Dizziness": {"AEDECOD": "Dizziness"},
        "Took aspirin": {"data": adcm, "where": {"CMDECOD": "Acetylsalicylic acid"}},
    },
    where={"TRTEMFL": "Y"},
)
```

### `by=`: circles for each group

Name the groups once in `ts.subject_data`:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
safety.plot.venn(adae, {"Itching": itching, "Redness": redness}, where={"TRTEMFL": "Y"})
```

### `colors=`, `size=`

A color for each set, and the width and height in inches:

```python
everybody.plot.venn(
    adae,
    {"Itching": itching, "Redness": redness},
    where={"TRTEMFL": "Y"},
    colors={"Itching": "#e08a00", "Redness": "#a3123a"},
    size=(4, 2.6),
)
```

[All words that figures share](index.md#words-of-all-figures)

### The numbers in the circles

`of` is the number of patients in the group:

```python
figure = safety.plot.venn(
    adae, {"Itching": itching, "Redness": redness}, where={"TRTEMFL": "Y"}
)
figure.numbers.head(4)
```

### When something is wrong

Four circles cannot show every combination:

```{.python .error}
everybody.plot.venn(
    adae,
    "AEDECOD",
    levels={"AEDECOD": ["Pruritus", "Erythema", "Rash", "Dizziness"]},
)
```

A list needs columns with yes and no:

```{.python .error}
ts.plot.venn(births, ["smokes", "race"], id="mother")
```
