{{signature}}

## Methods

`subject_data` returns a `SubjectData` object. It has a method for each type of table, with the same
name and the same parameters as the function. Each link leads to the function. The subjects, `id` and
`by` are known already, so you do not pass them again.

<div class="functions" markdown>

| Name | Example |
|---|---|
| [`.summary()`](summary.md) | `safety.summary(["AGE", "SEX"])` |
| [`.counts()`](counts.md) | `safety.counts(adae, {"AEDECOD": "Preferred term"})` |
| [`.over_time()`](over_time.md) | `safety.over_time(advs, "AVAL", time="AVISIT", within="PARAM")` |
| [`.crosstab()`](crosstab.md) | `safety.crosstab(adlb, rows="BNRIND", columns="ANRIND", within="PARAM", where={"AVISIT": "Week 24"})` |
| [`.correlations()`](correlations.md) | `safety.correlations(["AGE", "WEIGHTBL", "HEIGHTBL"])` |
| [`.survival()`](survival.md) | `safety.survival(adtte, time="AVAL", event={"CNSR": 0})` |
| [`.model()`](model.md) | `safety.model(kind="linear", value="WEIGHTBL", predictors=["AGE", "SEX"])` |
| [`.split_by()`](#split_by-a-table-for-each-subgroup) | `safety.split_by("SEX")` |
| [`.n`](#n-the-number-of-subjects) | `safety.n` |
| [`.plot`](plot/index.md) | `safety.plot.waterfall(adtr, "PCHG")` |

</div>

The data frame is the first argument. Without it, the method uses the data of the subjects. You can
override `by`, `levels`, `pool`, `total` and `labels` for a single table. A model has no `by`, `pool`
and `total`: its groups are one of the `predictors`. A table of correlations has none of them either: choose
one group with `where`.

[`ts.listing`](listing.md) and [`ts.from_numbers`](from_numbers.md) are functions only, not methods.

[`.stats()`](stats.md), [`.precision()`](precision.md), [`.headings()`](headings.md),
[`.texts()`](texts.md) and [`.blank_lines()`](blank_lines.md) set the style of all tables that you
create from the object.

## See also

| | |
|---|---|
| [`summary`](summary.md) | Descriptive statistics of the subjects |
| [`counts`](counts.md) | Number of subjects with an event |
| [`Result.stats`](stats.md), [`Result.precision`](precision.md) | Set the statistics and decimals of all tables |
| [Define the study population](../guide/subjects.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject, such as `adsl`. It must contain every subject of the
    study, also those without an event or a visit, because N and the percentages are based on it.
    Two rows for the same subject raise an error.

    Data with several rows for a subject, such as events or visits, are passed later, for example
    `safety.counts(adae, ...)`.

`id`
:   Column that identifies the subject, for example `id="USUBJID"`. The other data frames are joined
    on this column.

    If a data frame uses another name for it, pass that name in the call, for example
    `safety.counts(other, ..., id="patient_no")`. A subject that is only in the other data frame
    raises an error, because the group is unknown.

`by`
:   Column that defines the groups, for example the treatment. Each of its values becomes a column
    of the table, with N in the heading.

    - One column, for example `by="TRT01A"`.
    - Two columns, for example `by=["TRT01A", "SEX"]`. The headings of the first stand above those of
      the second.

    Default: one column with all subjects. The other data frames do not need this column. Subjects
    without a group are excluded, and a note counts them.

    If the column is only in another data frame, [add it to the subjects
    first](../guide/subjects.md#group-by-a-column-of-the-analysis-data).

    You can [change the groups for one table](#settings-for-one-table), for example with
    `safety.summary("AGE", by="SEX")`.

`where`
:   Selects the subjects, for example the safety population with `where={"SAFFL": "Y"}`. Only these
    subjects count in N, and only their events and visits are used.

    - The column has one value, for example `{"SEX": "F"}`.
    - The column has one of several values, for example `{"RACE": ["White", "Black"]}`.
    - A numeric comparison with `>`, `>=`, `<` or `<=`, for example `{"AGE": ">=65, <75"}`. A comma
      joins two of them.
    - The cell is empty, for example `{"WEIGHT": None}`.
    - Any value except one, or an empty cell, for example `{"RACE": "!=White"}`.

    If you name several columns, all conditions must be true.
    [All conditions](../guide/order.md#select-rows-with-where), also for dates.

    This `where` selects subjects. The `where` of a table with other data selects rows of those
    data, such as one visit.

`levels`
:   Order and names of the values of a column, for the groups and for every other column of the
    subjects.

    - A list sets the order, for example `{"TRT01A": ["Placebo", "Low Dose", "High Dose"]}`.
    - A dictionary also renames, for example `{"SEX": {"Women": "F", "Men": "M"}}`. The new name comes
      first, then the value in the data.
    - A list on the right combines values, for example
      `{"TRT01A": {"Any dose": ["Low Dose", "High Dose"]}}`.
    - A comparison makes categories of a number, for example `{"AGE": {"Below 65": "<65", "65 or more": ">=65"}}`.
      [Rules and an example](../guide/order.md#make-categories-of-a-number).

    A value that you do not list is excluded, and a note counts it. By default, the order [comes
    from the data](../guide/order.md#set-the-order-of-the-values).

`pool`
:   Adds a column that combines groups, for example `pool={"Any dose": ["Low Dose", "High Dose"]}`.
    The key is the heading of the new column. The original groups stay in the table. To replace them,
    use `levels`.

    If you rename the groups in `levels`, use the new names here.

    Two combined groups may share a group. With two columns in `by`, `pool` combines groups of the first.

`total`
:   Adds a column at the right with all subjects of the groups in the table. The groups that `levels`
    leaves out are not in it.

    - `True`: with the heading `Total`.
    - A string: with your own heading, for example `total="All patients"`.
    - `False`: no such column.

    With two columns in `by`, there is one such column for each value of the second. Without `by`, `total`
    has no effect.

`labels`
:   Labels for your columns, for example `labels={"AGE": "Age (years)"}`. They apply to all tables,
    also to columns of events and visits. Names that a table does not use are ignored. A label in the
    call of a table takes precedence. An empty label counts as no label.

    You do not need `labels` if the data frame has its labels in `data.attrs["labels"]`. [Where
    labels come from](../guide/names.md).

`weights`
:   Column with the survey weight of each row, that is, how many people it represents, for example
    `weights="stands_for"`. The results then estimate the whole population.

    Weights work with `.summary()`, `.compare()` and `.p_values()` if all columns are in this data
    frame. Other tables, such as `.counts()`, raise an error. Select subjects with `where` instead
    of filtering the data frame first, because the standard errors need the full sample.

`strata`
:   Column with the survey strata: the parts of the population that were sampled separately. Used
    together with `weights`. It affects intervals and p-values, not the estimates.

    For the strata of a randomized trial, use `.compare(strata=...)`.

`clusters`
:   Column with the primary sampling units of a survey, such as schools or towns. Used together with
    `weights`. People of one cluster are often alike, so the intervals usually become wider.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, and `adae` one row
for each adverse event.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
```

### Define the subjects once

`safety` is not a table. It stores the subjects and their groups, and has a method for each type
of table:

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
safety.summary(["AGE", "SEX"])
```

On its own, `safety` shows the number of subjects in each group:

```python
safety
```

The adverse events are in another data frame. They are joined on `USUBJID`, so the treatment of
each subject is known, and subjects without an event count in the denominator:

```python
safety.counts(adae, {"AEDECOD": "Adverse event"}, at_least="15%")
```

### `where=`: select subjects

One condition:

```python
ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SEX": "F"}).summary("AGE")
```

Several conditions must all be true. A list means "one of these values", and a string such as
`">=75"` is a comparison:

```python
older = {"AGE": ">=75", "RACE": ["White", "Black"]}
ts.subject_data(adsl, id="USUBJID", by="TRT01A", where=older).summary("SEX")
```

A `range` runs from the first number to below the last one, and `!=` means any other value:

```python
middle = {"AGE": range(65, 75), "RACE": "!=Black"}
ts.subject_data(adsl, id="USUBJID", by="TRT01A", where=middle).summary("SEX")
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
efficacy.summary("AGE")
```

### `levels=`: order, names and combined values

A list sets the order:

```python
order = {"TRT01A": ["Placebo", "Low Dose", "High Dose"]}
ts.subject_data(adsl, id="USUBJID", by="TRT01A", levels=order).summary("AGE")
```

A dictionary also renames the values. The new name comes first, then the value in the data:

```python
names = {
    "TRT01A": {"Placebo": "Placebo", "54 mg": "Low Dose", "81 mg": "High Dose"},
    "SEX": {"Women": "F", "Men": "M"},
}
ts.subject_data(adsl, id="USUBJID", by="TRT01A", levels=names).summary("SEX")
```

A list on the right combines several values:

```python
joined = {"TRT01A": {"Placebo": "Placebo", "Any dose": ["Low Dose", "High Dose"]}}
ts.subject_data(adsl, id="USUBJID", by="TRT01A", levels=joined).summary("AGE")
```

A comparison makes groups of a number:

```python
weight = {"WEIGHTBL": {"Below 60 kg": "<60", "60 kg or more": ">=60"}}
ts.subject_data(adsl, id="USUBJID", by="WEIGHTBL", levels=weight).summary(["AGE", "SEX"])
```

### `pool=`: add a combined group

The original groups stay, and the combined group is added:

```python
ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", pool={"Any dose": ["Low Dose", "High Dose"]}
).summary("AGE")
```

### `total=`: add a total column

```python
ts.subject_data(adsl, id="USUBJID", by="TRT01A", total=True).summary("AGE")
```

With your own label:

```python
ts.subject_data(adsl, id="USUBJID", by="TRT01A", total="All patients").summary("AGE")
```

The total holds the groups of the table. Here `levels` leaves out the low dose, so N is 158 and not 254:

```python
ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    levels={"TRT01A": ["Placebo", "High Dose"]},
    total="Placebo or high dose",
).summary("AGE")
```

### `by=`: two columns, or none

Two columns give two levels of headings:

```python
ts.subject_data(adsl, id="USUBJID", by=["TRT01A", "SEX"]).summary("AGE")
```

Without `by`, the table has a single column:

```python
ts.subject_data(adsl, id="USUBJID").summary(["AGE", "SEX"])
```

### `labels=`: label the columns

```python
named = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    labels={"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)"},
)
named.summary(["AGE", "WEIGHTBL"])
```

A SAS data set contains its labels. Pass them on, and leave out `labels`:

```python
import pyreadstat

sas, info = pyreadstat.read_xport("data/adsl.xpt")
sas.attrs["labels"] = info.column_names_to_labels
ts.subject_data(sas, id="USUBJID", by="TRT01A").summary(["AGE", "WEIGHTBL"])
```

### `.n`: the number of subjects

`n` is a number, for example for the title of a page. It follows `where`, so it always fits the tables:

```python
f"Safety population (N = {safety.n})"
```

`.n` is always one number for all subjects, also with `by` and with several columns in `by`. Subjects without a
treatment are counted too.

What you need for each case:

| You want the N of | Write | Result |
|---|---|---|
| All subjects | `safety.n` | `254` |
| Each group in the headings of a table | Nothing, it is always there. See [`.show_n()`](show_n.md) for other words | `N = 86` |
| Each block of `within` in a table | Nothing, it stands beside the name of the block | `N = 53` |
| Each group, as numbers | `split_by("TRT01A")`, see below | `86`, `96`, `72` |
| Each combination of two columns, as numbers | `split_by(["TRT01A", "SEX"])` | `53`, `33`, `55`, ... |

The numbers of each group, for example for a title or a sentence:

```python
arms = safety.split_by("TRT01A")
{arm: subjects.n for arm, subjects in arms.items()}
```

```python
f"Placebo (N = {arms['Placebo'].n}), High Dose (N = {arms['High Dose'].n})"
```

Treatment and sex together. Each key is a pair:

```python
pairs = safety.split_by(["TRT01A", "SEX"])
{pair: subjects.n for pair, subjects in pairs.items()}
```

```python
f"Women on placebo (N = {pairs['Placebo', 'F'].n})"
```

In a table with `within`, every block shows its own N in each group:

```python
safety.summary("AGE", within="SEX")
```

### `.split_by()`: a table for each subgroup

`split_by` divides the subjects by the values of a column. It returns a dictionary: each key is a value,
and each entry has the same methods as `safety`. N is the number of subjects in the subgroup.

```python
parts = safety.split_by("SEX")
parts["F"].summary("AGE")
```

In a loop, the key and `n` give the title of each page:

```python
for sex, subjects in parts.items():
    print(f"Sex: {sex} (N = {subjects.n})")
```

The keys are the names in the table, so after a change in `levels` they are the new names. They are always
text: the key of the number 1 is `"1"`.

```python
renamed = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"SEX": {"Women": "F", "Men": "M"}}
)
renamed.split_by("SEX")["Women"].summary("AGE")
```

A list of columns gives every combination that occurs, and each key is then a pair:

```python
list(safety.split_by(["SEX", "AGEGR1"]))
```

- A group without subjects in a subgroup keeps its column, with `N = 0`.
- Subjects with a missing value are in no subgroup, and a warning gives their number. Subjects with a value
  that `levels` leaves out are in no subgroup either.
- A subgroup can be divided again: `parts["F"].split_by("AGEGR1")`.

[More about subgroups](../guide/subgroups.md).

### One style for all tables

A method that you call on the result of `ts.subject_data` applies to every table created from
it:

```python
short = (
    ts.subject_data(adsl, id="USUBJID", by="TRT01A")
    .stats("mean (sd)")
    .precision(sd="data+1", percent=".0%")
)
short.summary(["AGE", "SEX"])
```

### Settings for one table

The call of a table can change these settings for this table only:

| In the call | Effect |
|---|---|
| `by="SEX"` | Other groups |
| `by=None` | No groups, one column with all subjects. With `pool`, also write `pool=None` |
| `total=True`, `pool={...}` | An additional column. `total=False` and `pool=None` remove it |
| `levels={...}`, `labels={...}` | Added to those of `ts.subject_data`. For the same column, the call applies |

```python
safety.counts(adae, {"AEDECOD": "Adverse event"}, by="SEX", at_least="15%")
```

```python
safety.summary(["AGE", "SEX"], by=None, levels={"SEX": {"Women": "F", "Men": "M"}})
```

### Data with other column names

If the subject column has another name in the second data frame, set `id` in the call:

```python
other = adae.rename(columns={"USUBJID": "patient_no"})
safety.counts(other, {"AEDECOD": "Adverse event"}, id="patient_no", at_least="15%")
```

[Change the columns, the groups or the names](../guide/subjects.md#change-the-columns-the-groups-or-the-names) in the user
guide.

### `weights=`, `strata=`, `clusters=`: survey data

In survey data, each row represents many people. `strata` and `clusters` describe the sampling
design: the sample was drawn separately in each stratum, and within a stratum whole clusters,
such as schools or counties, were drawn first:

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

A Polars data frame works in the same way:

```python
import polars as pl

people = ts.subject_data(pl.read_csv("data/adsl.csv"), id="USUBJID", by="TRT01A")
people.summary("AGE")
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
