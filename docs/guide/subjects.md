# Say once who the subjects are

A study has many tables, and all of them count the same people. `ts.subject_data` takes the
table with one row for each person and remembers who they are and how they are grouped.
Every table that you make from it follows.

| Word | What it means |
|---|---|
| Subject | One person, or one animal, that you count |
| `id=` | The column that names the subject |
| `by=` | The column with the groups |
| `N` | All subjects of a group, with or without an event |

## Start with the table of subjects

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
safety
```

`where=` picks the rows: here only the subjects with a `Y` in `SAFFL`. You write the names
of your own columns. The package knows no name by heart.

## Make every table from it

Describe the subjects:

```python
safety.summary(["AGE", "SEX"])
```

Count events from another table. Give that table first:

```python
safety.counts(adae, {"AEDECOD": "Term"}, where={"TRTEMFL": "Y"}, at_least="15%")
```

The table of events has no treatment column. The group belongs to the subject, so the package
looks it up through `USUBJID`. It also knows that 100% is everybody in the group: subjects
without an event are not in `adae`, and they still count.

If the other table has another name for the subject, or you want other groups:
[change the columns, the groups or the names](#change-the-columns-the-groups-or-the-names).

## Change the columns, the groups or the names

A call has two tables: the subjects, and the one that you give. Each word looks in one of them:

```{.python .skip}
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})  # adsl
safety.counts(adae, {"AEDECOD": "Term"}, where={"TRTEMFL": "Y"})                 # adae
```

| Word | Looks in |
|---|---|
| `id=`, `by=`, `where=` in `ts.subject_data` | `adsl`, the subjects |
| The columns and `where=` in the call | `adae`, the table that you give |
| `by=` in the call | `adsl`, the subjects |
| `id=` in the call | `adae`: its own name for the subject |

**Other groups in all tables.** Name another column of the subjects once:

```python
planned = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"SAFFL": "Y"})
```

**Other groups in one table.** Write `by=` in the call. `safety` itself does not change:

```python
safety.counts(adae, {"AEDECOD": "Term"}, by="SEX", at_least="20%")
```

**Other names for the groups, or joined groups.** The new name stands first, the value of your data
second:

```python
renamed = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    levels={"TRT01A": {"Placebo": "Placebo", "Active": ["Low Dose", "High Dose"]}},
)
renamed.counts(adae, {"AEDECOD": "Term"}, at_least="20%")
```

**The other table has another name for the subject.** Say it with `id=` in the call:

```python
other = adae.rename(columns={"USUBJID": "patient_no"})
safety.counts(other, {"AEDECOD": "Term"}, id="patient_no", at_least="20%")
```

**Everybody got both treatments (a crossover).** Then the group belongs to the event and not to the
person. `out_of=` is a table that says who got what, with one row for each person and treatment:

```python
got = pd.DataFrame({"patient": [1, 1, 2, 2, 3, 3], "given": ["Drug", "Placebo"] * 3})
events = pd.DataFrame({
    "patient": [1, 1, 2],
    "given": ["Drug", "Placebo", "Drug"],
    "effect": ["Headache", "Headache", "Nausea"],
})
crossed = ts.subject_data(pd.DataFrame({"patient": [1, 2, 3]}), id="patient")
crossed.counts(events, {"effect": "Term"}, by="given", out_of=got)
```

## See why each subject counts once

This is the smallest example that shows it. Six patients, five adverse events:

```python
patients = pd.DataFrame({
    "patient": [1, 2, 3, 4, 5, 6],
    "arm": ["Placebo"] * 3 + ["Drug"] * 3,
})
effects = pd.DataFrame({
    "patient": [1, 4, 4, 5, 5],
    "effect": ["Headache", "Headache", "Headache", "Headache", "Nausea"],
})

small = ts.subject_data(
    patients, id="patient", by="arm", levels={"arm": ["Placebo", "Drug"]}
)
small.counts(effects, {"effect": "Adverse event"})
```

Patient 4 had two headaches and counts once: 2 of 3, not 3 of 3. Patients 2, 3 and 6 had
nothing, and they are still in `N = 3`.

## Choose planned or actual treatment

In a trial, a few people get another treatment than planned. Tables of adverse events use the
treatment that somebody really got. Tables of the effect use the planned one. You choose
with `by=`, once for each set of tables:

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"SAFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
```

The difference is real. In these data 12 people were planned for the high dose and got the
low one. Adverse events by actual treatment, which is right:

```python
itch = {"AEDECOD": "Pruritus"}
safety.counts(adae, {"AEDECOD": "Term"}, where={"TRTEMFL": "Y", **itch})
```

The same by planned treatment, which is wrong for adverse events. The high dose now looks
safer than it was:

```python
efficacy.counts(adae, {"AEDECOD": "Term"}, where={"TRTEMFL": "Y", **itch})
```

## Use the names that your data already have

A SAS file knows that `WEIGHTBL` means "Baseline Weight (kg)". Read it with `pyreadstat` and
pass the labels on. Then you write only the column:

```python
import pyreadstat

adsl_sas, info = pyreadstat.read_xport("data/adsl.xpt")
labelled = ts.subject_data(
    adsl_sas, id="USUBJID", by="TRT01A", labels=info.column_names_to_labels
)
labelled.summary(["AGE", "WEIGHTBL", "SEX"]).stats("mean (sd)")
```

Three things can name a row. The first one that exists wins:

1. The text that you write: `{"WEIGHTBL": "Weight, kg"}`.
2. The label of the data.
3. The name of the column.

`labels=` is a plain dictionary, so you can also write it yourself:
`labels={"AGE": "Age (years)"}`.

## Parameters

| Word | What you write | If you leave it out |
|---|---|---|
| `id=` | The column that names the subject | You must write it |
| `by=` | The column with the groups. Two columns give two headings: `["TRT01A", "SEX"]` | One column for everybody |
| `where=` | Which subjects: `{"SAFFL": "Y"}` | All of them |
| `levels=` | [Order and names of the groups](order.md) | The order of the data, see there |
| `pool=` | [Joined groups](order.md#join-two-groups) | None |
| `total=` | `True`, or a heading such as `"All patients"` | No column for everybody |
| `labels=` | Names of the columns | The labels that the data have |

What you write in one call wins over what you said here:
`safety.summary(["AGE"], by="SEX")` has the sexes side by side, and only in that table.

## If it stops

| The message says | What to do |
|---|---|
| The data must have one row for each subject | You gave a table with many rows for a person. Give the table of subjects here, and the other one in the call |
| This table has no column ... | It has another name for the subject. Write it in the call: `id="patient_no"` |
| ... are not among the subjects | Your table of events has people who are not in the table of subjects. Add them, or leave their rows out |
| the two tables disagree about ... | The same person has one treatment here and another there. Find out which is right before you count |
