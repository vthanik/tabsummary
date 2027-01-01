{{signature}}

Say once who is counted and who got which treatment. Every table of the study then knows N and the treatment, also for
data without a treatment column, such as adverse events. If all you have is one data frame, [`ts.table`](table.md) is
enough.

## What you can do with it

`safety` is the result of `ts.subject_data(adsl, id="USUBJID", by="TRT01A")`:

<div class="names" markdown>

| You want | Call |
|---|---|
| A table of the subjects | `safety.table().add_summary("AGE").add_count("SEX")` |
| A table of adverse events | `safety.table(adae).add_count("AEDECOD", at_least="15%")` |
| A table of values at each visit | `safety.table(advs, sections=["PARAM", "AVISIT"]).add_summary("AVAL")` |
| Other columns for one table | `safety.table(columns="SEX").add_summary("AGE")` |
| A column with all subjects | `safety.table(total=True).add_summary("AGE")` |
| A page for each value | `safety.table(pages="SEX").add_summary("AGE")` |
| The number of subjects | `safety.n` |

</div>

The words of `.table()` are explained at [`ts.table`](table.md). `safety.plot` has all [figures](plot/index.md), for
example `safety.plot.waterfall(adtr, "PCHG")`.

## See also

| | |
|---|---|
| [`table`](table.md) | What stands beside each other, sections, pages, percentages |
| [`Table.pipe`](table/pipe.md) | One style for several tables |
| [Define who is counted](../guide/subjects.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject, such as `adsl`. It must contain every subject of the study, also those
    without an event or a visit, because N and the percentages are based on it. Two rows for the same subject raise an
    error.

    Data with several rows for a subject, such as events or visits, come later, for example `safety.table(adae)`.

`id`
:   Column that identifies the subject, for example `id="USUBJID"`. The other data frames are joined on this column, so
    it needs the same name there. `"row"` if each row is one person and there is no other data frame.

    A subject that is only in the other data frame raises an error, because the treatment is unknown.

`by`
:   Column that defines the groups, for example the treatment. Each of its values becomes a column of the table, with N
    in the heading.

    - One column, for example `by="TRT01A"`.
    - Two columns, for example `by=["TRT01A", "SEX"]`. The headings of the first stand above those of the second.

    Default: one column with all subjects. The other data frames do not need this column. If a subject has no group, the
    table stops: leave these subjects out with `where={"TRT01A": "not missing"}`, or fill the column. If the column is
    only in another data frame, [add it to the subjects first](../guide/subjects.md#the-group-is-only-in-the-records).

`where`
:   Selects the subjects, for example the safety population with `where={"SAFFL": "Y"}`. Only these subjects count in N,
    and only their events and visits are used.

    - The column has one value, for example `{"SEX": "F"}`.
    - It has one of several values, for example `{"RACE": ["White", "Black"]}`.
    - A comparison with `>`, `>=`, `<` or `<=`, for example `{"AGE": ">=65, <75"}`. A comma joins two of them.
    - There is a value, `{"WEIGHTBL": "not missing"}`, or there is none, `{"WEIGHTBL": None}`.
    - Any value except one, or an empty cell, for example `{"RACE": "!=White"}`.

    With several columns, all conditions must be true.
    [All conditions](../guide/order.md#select-rows-with-where), also for dates. The `where` of a table selects records,
    such as one visit, and leaves N as it is.

`levels`
:   Order and names of the values of a column, for the groups and for every other column.

    - A list sets the order, for example `{"TRT01A": ["Placebo", "Low Dose", "High Dose"]}`.
    - A dictionary also renames, the printed text first, for example `{"SEX": {"Women": "F", "Men": "M"}}`.
    - A list on the right combines values, for example `{"TRT01A": {"Any dose": ["Low Dose", "High Dose"]}}`.
    - A comparison makes classes of a number, for example `{"AGE": {"Below 65": "<65", "65 or more": ">=65"}}`.
    - The name of another column sorts by it, for example `{"TRT01A": "TRT01AN"}`.

    A value that you do not list is excluded, and a note counts it. By default, the order
    [comes from the data](../guide/order.md#set-the-order-of-the-values). `levels` of a table are added to these.

`labels`
:   Texts for your columns, for example `labels={"AGE": "Age (years)"}`. They apply to all tables, also to columns of
    events and visits. Names that a table does not use are ignored. `labels` of a table has precedence. Default: the
    labels of the data frame, or the names of the columns.
    [Labels of a SAS file](../guide/subjects.md#use-the-labels-of-a-sas-file).

`crossover`
:   `True` for a trial in which each subject takes several treatments, one after the other. The data then have one row
    for each subject and treatment, and N is the number of subjects who took each treatment. Without it, two rows for
    the same subject raise an error.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, and `adae` one row for each adverse
event.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
```

### Define the subjects once

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
safety.table().add_summary("AGE", stats="mean (sd)").add_count("SEX")
```

On its own, `safety` shows the number of subjects in each group:

```python
safety
```

The adverse events are joined on `USUBJID`. Subjects without an event count in the 100%:

```python
safety.table(adae).add_count("AEDECOD", at_least="15%")
```

### `where=`: select subjects

```python
older = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"AGE": ">=75", "RACE": ["White", "Black"]},
)
older.table().add_count("SEX")
```

### Two populations with planned and actual treatment

Safety tables usually use the actual treatment, efficacy tables the planned one:

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
efficacy.table().add_summary("AGE", stats="mean (sd)")
```

### `levels=`: order, names and combined values

The printed text comes first, then the value in the data:

```python
names = {
    "TRT01A": {"Placebo": "Placebo", "Any dose": ["Low Dose", "High Dose"]},
    "SEX": {"Women": "F", "Men": "M"},
}
ts.subject_data(adsl, id="USUBJID", by="TRT01A", levels=names).table().add_count("SEX")
```

A comparison makes groups of a number:

```python
weight = {"WEIGHTBL": {"Below 60 kg": "<60", "60 kg or more": ">=60"}}
by_weight = ts.subject_data(adsl, id="USUBJID", by="WEIGHTBL", levels=weight)
by_weight.table().add_count("SEX")
```

### `by=`: two columns, or none

```python
two = ts.subject_data(adsl, id="USUBJID", by=["TRT01A", "SEX"])
two.table().add_summary("AGE", stats="mean (sd)")
```

Without `by`, the table has a single column:

```python
ts.subject_data(adsl, id="USUBJID").table().add_count("SEX")
```

### `labels=`: label the columns

```python
named = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    labels={"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)"},
)
named.table().add_summary("AGE", "WEIGHTBL", stats="mean (sd)")
```

A SAS data set contains its labels. Pass them on, and leave out `labels`:

```python
import pyreadstat

sas, info = pyreadstat.read_xport("data/adsl.xpt")
sas.attrs["labels"] = info.column_names_to_labels
from_sas = ts.subject_data(sas, id="USUBJID", by="TRT01A")
from_sas.table().add_summary("AGE", "WEIGHTBL", stats="mean (sd)")
```

### `crossover=True`: several treatments for each subject

```python
trial = pd.read_csv("data/crossover.csv")
both = ts.subject_data(trial, id="SUBJECT", by="TREATMENT", crossover=True)
both.table().add_summary("AUC", "CMAX", stats="mean (sd)")
```

[`.add_comparison()`](table/add_comparison.md#the-same-subjects-in-both-treatments) then needs a paired test.

### `.n`: the number of subjects

`n` is one number for all subjects, for example for a title. It follows `where`, so it always fits the tables:

```python
f"Safety population (N = {safety.n})"
```

| You want the N of | Write | Result |
|---|---|---|
| All subjects | `safety.n` | `254` |
| Each group in the headings of a table | Nothing, it is always there. [Another text](table/look.md#column_headings) | `(N=86)` |
| Each page of a table | Nothing, N is counted again on each page if `pages` is a column of the subjects | `(N=53)` |
| Each section or subgroup of a table | Nothing, it stands beside the name of the section. If the columns are treatments, each has its own N there | `(N=53)` |
| One group, as a number | `n` of a second object, as below | `86` |

For a number in a text, define the smaller group too. Its `n` counts only these subjects:

```python
placebo = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y", "TRT01A": "Placebo"})
f"Placebo (N = {placebo.n})"
```

### Data with other column names

Give the column with the subject the same name first:

```python
other = pd.DataFrame({"patient_no": ["01-701-1015", "01-701-1023"], "term": "Rash"})
safety.table(other.rename(columns={"patient_no": "USUBJID"})).add_count("term")
```

### Polars

A Polars data frame works in the same way:

```python
import polars as pl

people = ts.subject_data(pl.read_csv("data/adsl.csv"), id="USUBJID", by="TRT01A")
people.table().add_summary("AGE", stats="mean (sd)")
```

### Errors

A column that does not exist. The message suggests the closest name:

```{.python .error}
ts.subject_data(adsl, id="USUBJID", by="TRT01")
```

Two rows for the same subject, who would be counted twice:

```{.python .error}
twice = pd.concat([adsl, adsl.head(2)])
ts.subject_data(twice, id="USUBJID", by="TRT01A")
```
