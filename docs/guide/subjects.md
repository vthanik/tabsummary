# Define the study population

All tables of a study should count the same subjects in the same groups. `ts.subject_data` takes the
data set with one row per subject and stores the population and the grouping. Every table that you
create from it uses them.

| Term | Meaning |
|---|---|
| Subject | The person or animal that is counted |
| `id` | The column that identifies the subject |
| `by` | The column that defines the groups |
| `N` | The number of subjects in a group, with or without an event. It is the denominator |

## Start with the subject-level data

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
safety
```

`where` selects the rows: here, the subjects with `"Y"` in `SAFFL`. Column names are always yours. The
package does not expect any particular name. The names of the CDISC standards are listed in
[ADaM and SDTM data](cdisc.md).

## Create every table from it

Describe the subjects:

```python
safety.summary(["AGE", "SEX"])
```

Count events from another data set. Pass that data set first:

```python
safety.counts(adae, {"AEDECOD": "Preferred term"}, where={"TRTEMFL": "Y"}, at_least="15%")
```

The event data, here `adae`, do not need a treatment column. Treatment is a property of the subject, so
the package looks it up in the subject-level data, here in `adsl` by `USUBJID`. The denominator is the
number of subjects in the group, so subjects without an event, who have no row in `adae`, are still
included.

If the event data use another subject identifier, or if you need other groups, see [Change the
columns, the groups or the names](#change-the-columns-the-groups-or-the-names).

## Change the columns, the groups or the names

A call uses two data sets: the subjects, and the one that you pass. Each parameter refers to one of
them:

```{.python .skip}
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})  # adsl
safety.counts(adae, {"AEDECOD": "Preferred term"}, where={"TRTEMFL": "Y"})                 # adae
```

| Parameter | Refers to |
|---|---|
| `id`, `by`, `where` in `ts.subject_data` | The subject-level data, here `adsl` |
| The columns and `where` in the call | The data set that you pass, here `adae` |
| `by` in the call | The subject-level data, here `adsl` |
| `id` in the call | The data set that you pass, here `adae`: its own name for the subject identifier |

**Other groups in all tables.** Name another grouping column when you define the subjects:

```python
planned = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"SAFFL": "Y"})
```

**Other groups in one table.** Use `by` in the call. `safety` itself does not change:

```python
safety.counts(adae, {"AEDECOD": "Preferred term"}, by="SEX", at_least="20%")
```

**New group labels, or combined groups.** Write the new label first, then the value in the data:

```python
renamed = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    levels={"TRT01A": {"Placebo": "Placebo", "Active": ["Low Dose", "High Dose"]}},
)
renamed.counts(adae, {"AEDECOD": "Preferred term"}, at_least="20%")
```

**A different subject identifier in the event data.** Name it with `id` in the call:

```python
other = adae.rename(columns={"USUBJID": "patient_no"})
safety.counts(other, {"AEDECOD": "Preferred term"}, id="patient_no", at_least="20%")
```

**A different treatment column in the event data.** In CDISC data, the subjects often have `TRT01A` and
the events `TRTA`. You do not have to rename anything. `by` always names the column of the subjects, and
the treatment column of the events is not used:

```python
treated = adsl.set_index("USUBJID")["TRT01A"]
with_trta = adae.assign(TRTA=adae["USUBJID"].map(treated))
safety.counts(with_trta, {"AEDECOD": "Preferred term"}, at_least="20%")
```

Naming the column of the events, for example `by="TRTA"`, raises an error, because subjects without an
event have no `TRTA`, and N would be too small.

The package does not compare two columns with different names. If you want this check, give them the same
name: `adae.rename(columns={"TRTA": "TRT01A"})`. The call then stops if a subject has one treatment in
the events and another one in the subject-level data.

**Crossover studies.** Each subject receives several treatments, so the treatment belongs to the event
and not to the subject. `out_of` is a data set with one row per subject and treatment received:

```python
got = pd.DataFrame({"patient": [1, 1, 2, 2, 3, 3], "given": ["Drug", "Placebo"] * 3})
events = pd.DataFrame({
    "patient": [1, 1, 2],
    "given": ["Drug", "Placebo", "Drug"],
    "effect": ["Headache", "Headache", "Nausea"],
})
crossed = ts.subject_data(pd.DataFrame({"patient": [1, 2, 3]}), id="patient")
crossed.counts(events, {"effect": "Adverse event"}, by="given", out_of=got)
```

## Group by a column of the analysis data

Where is the group that you want? The answer decides what to do:

| The group is in | Example | What to do |
|---|---|---|
| Both data sets, with two names | `TRTSEQP` in the subjects, `SEQ` in the laboratory data | Name the column of the subjects. No merge |
| The analysis data only | `COHORT` in the laboratory data | Add it to the subjects with a merge |

A small crossover study shows both. `TRTSEQP` is the sequence of the treatments: `AB` means first A, then B.

```python
subjects = pd.DataFrame({
    "USUBJID": [1, 2, 3, 4, 5, 6],
    "TRTSEQP": ["AB", "BA", "AB", "BA", "AB", "BA"],
})
labs = pd.DataFrame({
    "USUBJID": [1, 2, 3, 4, 5],
    "SEQ": ["AB", "BA", "AB", "BA", "AB"],
    "COHORT": ["Young", "Young", "Older", "Older", "Older"],
    "AVAL": [21, 25, 34, 30, 41],
})
```

### The same group has two names

Write the name that it has in the subject-level data. The package finds the sequence of each laboratory
result by `USUBJID`, and `SEQ` is not used:

```python
study = ts.subject_data(subjects, id="USUBJID", by="TRTSEQP")
study.summary(labs, {"AVAL": "ALT (U/L)"})
```

To check that both data sets agree, give the column the same name in the call. The table is the same. If a
subject has another sequence in the laboratory data, the call stops with an error:

```python
study.summary(labs.rename(columns={"SEQ": "TRTSEQP"}), {"AVAL": "ALT (U/L)"})
```

### The group is only in the analysis data

`by="COHORT"` raises an error, because the subjects have no such column. Keep one row for each subject, and
merge:

```python
cohorts = labs[["USUBJID", "COHORT"]].drop_duplicates()
with_cohort = subjects.merge(cohorts, on="USUBJID", how="left", validate="one_to_one")

by_cohort = ts.subject_data(
    with_cohort, id="USUBJID", by="COHORT", levels={"COHORT": ["Young", "Older"]}
)
by_cohort.summary(labs, {"AVAL": "ALT (U/L)"})
```

Subject 6 has no laboratory result, so nobody knows the cohort. The table leaves this subject out of N, and
the note says so. For this reason, do not take the group from adverse events: subjects without an event would
be missing from N. Take it from data in which every subject has a row.

If a subject has more than one value, for example a treatment for each period, the merge stops with an error.
Use `out_of` then, as for the [crossover studies](#change-the-columns-the-groups-or-the-names) above.

## Each subject is counted once

A small example with six patients and five adverse events:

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

Patient 4 had two headaches and is counted once: 2 of 3 patients, not 3 of 3. Patients 2, 3 and 6 had
no adverse event, and they are still included in `N = 3`.

## Planned or actual treatment

In a trial, some subjects receive a treatment other than the one planned. Safety tables usually group
subjects by actual treatment, and efficacy tables by planned treatment. Set the grouping with `by`,
once for each population:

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

In these data, 12 subjects were randomized to the high dose but received the low dose. Adverse events by
actual treatment, the correct choice for safety:

```python
itch = {"AEDECOD": "Pruritus"}
safety.counts(adae, {"AEDECOD": "Preferred term"}, where={"TRTEMFL": "Y", **itch})
```

By planned treatment, the same events are partly assigned to the wrong dose. The high dose appears
safer than it was:

```python
efficacy.counts(adae, {"AEDECOD": "Preferred term"}, where={"TRTEMFL": "Y", **itch})
```

## Use the labels of a SAS file

A SAS transport file stores labels such as `Baseline Weight (kg)` for `WEIGHTBL`. Read the file with
`pyreadstat` and pass the labels to `labels`. You then only need the column names:

```python
import pyreadstat

adsl_sas, info = pyreadstat.read_xport("data/adsl.xpt")
labelled = ts.subject_data(
    adsl_sas, id="USUBJID", by="TRT01A", labels=info.column_names_to_labels
)
labelled.summary(["AGE", "WEIGHTBL", "SEX"]).stats("mean (sd)")
```

The text of a row label is the first of these that exists:

1. The label in the call, for example `{"WEIGHTBL": "Weight, kg"}`.
2. The label from `labels`.
3. The column name.

`labels` is a normal dictionary, so you can also write it yourself, for example
`labels={"AGE": "Age (years)"}`.

## Parameters

| Parameter | Value | Default |
|---|---|---|
| `id` | The column that identifies the subject | Required |
| `by` | The grouping column. Two columns give two levels of headings, for example `["TRT01A", "SEX"]` | One column with all subjects |
| `where` | The subjects to include, for example `{"SAFFL": "Y"}` | All subjects |
| `levels` | [Order and labels of the groups](order.md) | The order in the data |
| `pool` | [Combined groups](order.md#combine-two-groups) | None |
| `total` | `True`, or a heading such as `"All patients"` | No total column |
| `labels` | Labels of the columns | The labels stored in the data |

A parameter in a single call takes precedence. For example, `safety.summary(["AGE"], by="SEX")` groups by
sex, in that table only.

## Common errors

| Message | What to do |
|---|---|
| The data must have one row for each subject | The data set has several rows per subject. Use the subject-level data here, and pass the other data set in the call |
| `by=`: ... is only in this table | The column is in the data set that you pass, but not in the subject-level data. Name the grouping column of the subjects, or [add the column to them](#group-by-a-column-of-the-analysis-data) |
| This table has no column ... | The subject identifier has another name in this data set. Name it in the call, for example `id="patient_no"` |
| ... are not among the subjects | The event data contain subjects who are not in the subject-level data. Add them, or exclude their rows |
| the two tables disagree about ... | The same subject has different treatments in the two data sets. Find out which is correct before you continue |
