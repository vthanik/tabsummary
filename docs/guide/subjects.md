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
# id, by and where refer to adsl
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

# the columns and where refer to adae
safety.counts(adae, {"AEDECOD": "Preferred term"}, where={"TRTEMFL": "Y"})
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
| Both data sets, with two names | `TRT01A` in `adsl`, `TRTA` in the adverse events and the laboratory data | Name the column of the subjects. No merge |
| The analysis data only, one value per subject | The kidney function at baseline, in the laboratory data | Add it to the subjects with a merge |
| The analysis data only, several values per subject | The treatment of each period in a crossover study | Use `out_of`, as for the [crossover studies](#change-the-columns-the-groups-or-the-names) above |

### The same group has two names

In CDISC data, the treatment is `TRT01A` in the subject-level data and `TRTA` in the adverse events. Here are
adverse events with such a column:

```python
treated = adsl.set_index("USUBJID")["TRT01A"]
events = adae.assign(TRTA=adae["USUBJID"].map(treated))
events[["USUBJID", "TRTA", "AEDECOD"]].head(3)
```

Write the name that the column has in the subject-level data, `by="TRT01A"`. You do not merge or rename
anything. The package finds the treatment of each event by `USUBJID`, and `TRTA` is not used:

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
safety.counts(events, {"AEDECOD": "Preferred term"}, at_least="20%")
```

The other name, `by="TRTA"`, raises an error. Subjects without an adverse event have no `TRTA`, so N would be
too small.

To check that both data sets agree, give the column the same name in the call. The table is the same. If a
subject has another treatment in the events, the call stops with an error:

```python
same_name = events.rename(columns={"TRTA": "TRT01A"})
safety.counts(same_name, {"AEDECOD": "Preferred term"}, at_least="20%")
```

### The group is only in the analysis data

Do patients with a high creatinine at the start, a sign of weak kidneys, have more adverse events? The answer
needs a group that `adsl` does not have. It is in the laboratory data: `BNRIND` compares the baseline value with
the normal range. `by="BNRIND"` alone raises an error, because the subjects have no such column.

Keep one row for each subject, and merge:

```python
adlb = pd.read_csv("data/adlb.csv")
start = adlb[(adlb["PARAMCD"] == "CREAT") & (adlb["AVISIT"] == "Baseline")]
with_kidney = adsl.merge(
    start[["USUBJID", "BNRIND"]], on="USUBJID", how="left", validate="one_to_one"
)

kidney = ts.subject_data(
    with_kidney,
    id="USUBJID",
    by="BNRIND",
    where={"SAFFL": "Y"},
    levels={"BNRIND": {"Not high": ["LOW", "NORMAL"], "High": "HIGH"}},
    labels={"BNRIND": "Creatinine at baseline"},
)
kidney.counts(
    adae,
    {"AEDECOD": "Preferred term"},
    where={"TRTEMFL": "Y"},
    top_rows={"Any adverse event": "any"},
    at_least="15%",
)
```

Only 11 patients have a high value, so this table shows the method and not a result.

**Patients without a baseline value** have no group. The table leaves them out of N, and a note says how many
they are.

Take the group from data in which every subject has a row, and not from the adverse events: subjects without an
event would be missing from N. If a subject has more than one value, `validate="one_to_one"` stops the merge with
an error.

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
