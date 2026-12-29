{{signature}}

## See also

| | |
|---|---|
| [`summary`](summary.md) | Describe the subjects |
| [`counts`](counts.md) | Count subjects with an event |
| [`Result.stats`](stats.md), [`Result.precision`](precision.md) | Change the numbers of all tables at once |
| [One population for all tables](../guide/subjects.md) | The guide to it |

## Parameters

`data`
:   The table of the people, from pandas or Polars, with one row for each person. In a trial this is
    `adsl`. It must hold everybody who belongs to the study, also those without an event or a visit,
    because N and the 100% come from it.

    Two rows for one person stop the call. Tables with many rows for a person, such as events or
    visits, do not come here. You give them later: `safety.counts(adae, ...)`.

`id`
:   The column that names the person: `id="USUBJID"`. You must write it. Each other table is joined
    through this column, so it needs the same column with the same values.

    If another table calls it differently, write `id=` in the call too:
    `safety.counts(other, ..., id="patient_no")`. A person who is only in the other table stops the
    call, because nobody knows the group.

`by`
:   The column that holds the groups, for example the treatment. Each of its values becomes one
    column of the tables, with N above it.

    - One name: `by="TRT01A"`.
    - Two names, `by=["TRT01A", "SEX"]`: two headings, the first one above the second.

    If you leave it out, the tables have one column with everybody. The other tables do not need the
    treatment. People without a group are left out, and a note counts them.

    In one call you can write `by=` again: `safety.summary("AGE", by="SEX")`. It then wins, for this
    table only. The same is true for `levels=`, `pool=`, `total=` and `labels=`.

`where`
:   Which people belong to the tables, for example the safety population: `where={"SAFFL": "Y"}`. N
    counts only them. The rows of the others are also left out of events and visits.

    What you can write as a condition:

    - One value: `{"SEX": "F"}`.
    - One of several values: `{"RACE": ["White", "Black"]}`.
    - A rule for numbers with `>`, `>=`, `<` or `<=`: `{"AGE": ">=65"}`. Two rules together:
      `{"AGE": ">=65, <75"}`.
    - An empty cell: `{"DCSREAS": None}`.

    With two columns, both must be true. This `where=` picks people. The `where=` in a call with
    another table picks rows of that table, such as one visit.

`levels`
:   The order and the names of values, for the groups and for any other column of the people. The
    name of the column stands first, then one of these:

    - A list gives the order: `{"TRT01A": ["Placebo", "Low Dose", "High Dose"]}`.
    - A dictionary also gives new names. Your text stands first, the value in your data second:
      `{"SEX": {"Women": "F", "Men": "M"}}`.
    - A list as the value joins values: `{"TRT01A": {"Any dose": ["Low Dose", "High Dose"]}}`.

    A value that you do not name is left out, and a note counts it. If you write nothing, the order
    comes from the data. [How it is found](../guide/order.md#put-the-values-in-your-order).

`pool`
:   One more column for groups that you join: `pool={"Any dose": ["Low Dose", "High Dose"]}`. Your
    heading stands first, then the groups. The single groups stay. Use `levels=` if you want the
    joined column only.

    If you give the groups new names in `levels=`, write the new names here.

`total`
:   One more column with everybody, at the right side.

    - `True`: the heading is "Total".
    - A text: your own heading, `total="All patients"`.
    - `False`: no such column.

`labels`
:   The names of your columns as the reader sees them: `labels={"AGE": "Age (years)"}`. One
    dictionary serves all tables, also for columns of events or visits: each table takes only what
    it needs. A text that you write in a call, `{"AGE": "Age"}`, wins over it.

    You do not need it if your table has labels already, in `data.attrs["labels"]`. [Where they come
    from](../guide/names.md).

`weights`
:   Only for a survey, where one row stands for many people. Name the column that says for how many:
    `weights="stands_for"`. The numbers are then for the whole country and not for those who were
    asked.

    It works for `.summary()`, with `.compare()` and `.p_values()`, if everything stands in this one
    table. Other questions, such as `.counts()`, stop with a message. Pick people with `where=` and
    do not cut the data before, because the intervals need to know everybody who was asked.

`strata`
:   Only for a survey, together with `weights=`: the column with the parts of the country, or other
    groups, from which people were drawn separately. It changes the intervals and p-values, not the
    mean.

    For the strata of a trial write `.compare(strata=...)`.

`clusters`
:   Only for a survey, together with `weights=`: the column with what was drawn first, such as
    schools or towns. People of one town are often alike, so the intervals get wider.

## Examples

The data are from a public CDISC study: `adsl` has one row for each patient, `adae` one row for each
adverse event.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
```

### Say it once, then ask

`safety` is not a table yet. It remembers who the subjects are, and every question starts from it.

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
safety.summary(["AGE", "SEX"])
```

The events are in another table. `safety` finds the treatment of each patient through `USUBJID`. A
patient with no event still belongs to the 100%.

```python
safety.counts(adae, {"AEDECOD": "Adverse event"}, at_least="15%")
```

### `where=`: only some subjects

One condition:

```python
ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SEX": "F"}).summary("AGE")
```

Several conditions must all be true. A list means "one of these", and a text such as `">=75"`
compares:

```python
older = {"AGE": ">=75", "RACE": ["White", "Black"]}
ts.subject_data(adsl, id="USUBJID", by="TRT01A", where=older).summary("SEX")
```

### Two populations, planned and actual treatment

Safety tables take the treatment that a patient really got. Efficacy tables take the planned one.

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
efficacy.summary("AGE")
```

### `levels=`: order, names and joined values

A list gives the order:

```python
order = {"TRT01A": ["Placebo", "Low Dose", "High Dose"]}
ts.subject_data(adsl, id="USUBJID", by="TRT01A", levels=order).summary("AGE")
```

A dictionary also gives new names. The new name stands first, the value of your data second:

```python
names = {
    "TRT01A": {"Placebo": "Placebo", "54 mg": "Low Dose", "81 mg": "High Dose"},
    "SEX": {"Women": "F", "Men": "M"},
}
ts.subject_data(adsl, id="USUBJID", by="TRT01A", levels=names).summary("SEX")
```

A list as the value joins groups:

```python
joined = {"TRT01A": {"Placebo": "Placebo", "Any dose": ["Low Dose", "High Dose"]}}
ts.subject_data(adsl, id="USUBJID", by="TRT01A", levels=joined).summary("AGE")
```

### `pool=`: one more column for joined groups

The single groups stay, and the joined one stands beside them:

```python
ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", pool={"Any dose": ["Low Dose", "High Dose"]}
).summary("AGE")
```

### `total=`: a column with everybody

```python
ts.subject_data(adsl, id="USUBJID", by="TRT01A", total=True).summary("AGE")
```

With your own heading:

```python
ts.subject_data(adsl, id="USUBJID", by="TRT01A", total="All patients").summary("AGE")
```

### `by=`: two columns, or none

Two columns give two headings, one above the other:

```python
ts.subject_data(adsl, id="USUBJID", by=["TRT01A", "SEX"]).summary("AGE")
```

Without `by=` there is one column:

```python
ts.subject_data(adsl, id="USUBJID").summary(["AGE", "SEX"])
```

### `labels=`: names for your columns

```python
named = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    labels={"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)"},
)
named.summary(["AGE", "WEIGHTBL"])
```

A SAS file has the names already. Give them to the table, and leave `labels=` out:

```python
import pyreadstat

sas, info = pyreadstat.read_xport("data/adsl.xpt")
sas.attrs["labels"] = info.column_names_to_labels
ts.subject_data(sas, id="USUBJID", by="TRT01A").summary(["AGE", "WEIGHTBL"])
```

### A first look at the people

[`.describe()`](describe.md) gives one line for each column, or for those that you name:

```python
safety.describe(["AGE", "WEIGHTBL", "RACE"])
```

### One style for all tables

A step after `ts.subject_data` changes every table that comes from it:

```python
short = (
    ts.subject_data(adsl, id="USUBJID", by="TRT01A")
    .stats("mean (sd)")
    .precision(sd="data+1", percent=".0%")
)
short.summary(["AGE", "SEX"])
```

### Another table, with other names

Each question can have its own groups. `by=` in the call is a column of the subjects:

```python
safety.counts(adae, {"AEDECOD": "Adverse event"}, by="SEX", at_least="15%")
```

If the other table calls the subject something else, say it with `id=` in the call:

```python
other = adae.rename(columns={"USUBJID": "patient_no"})
safety.counts(other, {"AEDECOD": "Adverse event"}, id="patient_no", at_least="15%")
```

[More cases](../guide/subjects.md#change-the-columns-the-groups-or-the-names)

### `weights=`, `strata=`, `clusters=`: a survey

In a survey each row stands for many people. The sample was drawn in parts (`strata=`), and in each
part whole schools or counties were drawn first (`clusters=`).

```python
survey = pd.DataFrame({
    "person": range(1, 13),
    "region": ["North"] * 6 + ["South"] * 6,
    "town": [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6],
    "stands_for": [50, 50, 80, 80, 60, 60, 500, 500, 420, 420, 450, 450],
    "sleep": [7.5, 6.0, 8.0, 6.5, 7.0, 5.5, 8.0, 7.0, 6.5, 6.0, 7.5, 7.0],
})
ts.subject_data(
    survey, id="person", weights="stands_for", strata="region", clusters="town"
).summary({"sleep": "Hours of sleep"}).stats(["mean (ci)", "n_unweighted"])
```

### Polars

A table of Polars works in the same way:

```python
import polars as pl

people = ts.subject_data(pl.read_csv("data/adsl.csv"), id="USUBJID", by="TRT01A")
people.summary("AGE")
```

### When something is wrong

A name that is not in your data stops, and the message shows the nearest one:

```{.python .error}
ts.subject_data(adsl, id="USUBJID", by="TRT01")
```

Two rows for one subject stop too, because one patient would count twice:

```{.python .error}
twice = pd.concat([adsl, adsl.head(2)])
ts.subject_data(twice, id="USUBJID", by="TRT01A")
```
