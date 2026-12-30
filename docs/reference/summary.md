{{signature}}

## See also

| | |
|---|---|
| [`Result.stats`](stats.md) | Choose the statistics |
| [`Result.precision`](precision.md) | Set the number of decimals |
| [`Result.compare`](compare.md), [`Result.p_values`](p_values.md) | Compare the groups |
| [`subject_data`](subject_data.md) | Define the subjects once, for many tables |
| [Describe groups of subjects](../guide/describe.md) | User guide |

## Parameters

`data`
:   Data frame to describe, with one row for each subject. If a subject has several rows, also pass
    `id`.

`columns`
:   Columns to describe. Each one becomes a block of rows, in the given order.

    - A list of columns, for example `["AGE", "SEX"]`. The row label is the label of the column, or
      its name.
    - A dictionary with your own labels, for example `{"AGE": "Age (years)"}`.
    - Left out: every column, except identifiers and free text, which a note names. These are text columns
      in which nearly every value is different.

    A numeric column shows n, mean (SD), median, and min and max. Any other column shows the count
    and percent of each value. Change this with [`.stats()`](stats.md). A numeric column is treated
    as a category if you list its values in `levels`.

`by`
:   Column that defines the groups, for example the treatment. Each of its values becomes a column
    of the table, with N in the heading.

    - One column, for example `by="TRT01A"`.
    - Two columns, for example `by=["TRT01A", "SEX"]`. The headings of the first stand above those of
      the second.

    Default: one column with all subjects.

`flags`
:   Rows that count the subjects who meet a condition: `flags={"Older than 75": {"AGE": ">75"}}`.
    The key is the label of the row.

    - The column has one value, for example `{"SEX": "F"}`.
    - The column has one of several values, for example `{"RACE": ["White", "Black"]}`.
    - A numeric comparison with `>`, `>=`, `<` or `<=`, for example `{"AGE": ">=65, <75"}`. A comma
      joins two of them.
    - The cell is empty, for example `{"WEIGHT": None}`.
    - Any value except one, or an empty cell, for example `{"RACE": "!=White"}`. `"!="` alone means
      that the cell is not empty.
    - A comparison with a date, for example `{"TRTSDT": ">=2013-01-01"}` for a treatment that started
      on this day or later. [Dates and times](../guide/order.md#select-dates-and-times).

    If you name several columns, all conditions must be true.
    [All conditions](../guide/order.md#select-rows-with-where).

    By default, 100% are the subjects with a value in these columns, and with `percent_of="group"` all
    subjects of the group. If the column holds only one value, such as `Y`, an empty cell counts as no, and
    a note gives the number.

`where`
:   Selects rows of `data`, for example the efficacy population: `where={"EFFFL": "Y"}`. The
    conditions are written as in `flags`. N counts only the selected subjects. Default: all rows.

    If you use `out_of`, `where` selects rows of `data` only, for example one visit, and N stays the
    number of all subjects.

`within`
:   Column that splits the table into blocks, one below the other. For example, `within="SEX"`
    repeats all rows for women and for men. A list nests the blocks, for example `["COUNTRY",
    "SEX"]`. A dictionary also prints a label above the rows, for example `{"SEX": "Sex"}`.

`levels`
:   Order and names of the values of a column. It applies to the rows, to the groups in `by` and to
    the blocks in `within`.

    - A list sets the order, for example `{"SEX": ["M", "F"]}`.
    - A dictionary also renames, for example `{"SEX": {"Women": "F", "Men": "M"}}`. The new name comes
      first, then the value in the data.
    - A list on the right combines values, for example `{"RACE": {"White": "White", "Another":
      ["Black", "Asian"]}}`.
    - A comparison makes categories of a number, for example `{"AGE": {"Below 65": "<65", "65 or more": ">=65"}}`.
      [Rules and an example](../guide/order.md#make-categories-of-a-number).

    A value that you list is always shown, with 0 if nobody has it. A value that you do not list is
    excluded, and a note counts it. By default, the order [comes from the
    data](../guide/order.md#set-the-order-of-the-values).

`pool`
:   Adds a column that combines groups: `pool={"Any dose": ["Low Dose", "High Dose"]}`. The key is
    the heading of the new column. The original groups stay in the table. To replace them, use
    `levels`.

    Two combined groups may share a group. With two columns in `by`, `pool` combines groups of the first.

`total`
:   Adds a column at the right with all subjects of the groups in the table. The groups that `levels`
    leaves out are not in it.

    - `True`: with the heading `Total`.
    - `False`: no such column.
    - A string: with your own heading, for example `total="All patients"`.

    With two columns in `by`, there is one such column for each value of the second. Without `by`, `total`
    has no effect.

`percent_of`
:   Denominator of the percentages.

    - `"known"`: the subjects of the group with a value.
    - `"group"`: all subjects of the group, which is the N in the heading.
    - `"row"`: all subjects of the row, so that the groups of a row add up to 100%.

    For example, 80 of 100 subjects answered and 40 said yes. That is 50% with `"known"` and 40%
    with `"group"`. A note names the denominator for `"row"`, and for `"known"` if values are
    missing.

`known`
:   Adds a row above the categories with the number of subjects who have a value.

    - `True`: the row is labeled `n`.
    - A string: your own label, for example `known="Assessed"`.
    - A list of columns: only these have the row, for example `known=["RACE"]`.

    Default: no such row. It is not available with `across`.

`missing`
:   Label of the row that counts missing values. The row appears only if values are missing.

    By default, only categories have this row, with the label `Missing`. If a numeric column has missing
    values and the table does not show `n`, a note counts them for each group.

    - `True`: numeric columns have the row too, if the table does not show `n`. Without `.stats()` it
      shows `n`, so nothing changes.
    - `False`: no such row for any column. A note then counts the missing values.
    - A string: your own label, for example `missing="Not known"`.
    - A list of columns: only these have the row, for example `missing=["RACE"]`.

    The row is at the bottom. `levels` can [put it in another place](../guide/order.md#put-the-missing-values-first-or-last).

    The row has a percent only if missing values are part of the denominator, that is, with
    `percent_of="group"` or `"row"`. Rows of `flags` never have the row.

`missing_column`
:   Adds a column directly after the row labels with the number of subjects without a value, over all
    groups. Default: `False`, no such column.

    - `True`: with the heading `Missing`.
    - A string: your own heading, for example `missing_column="Missing, n"`.

    Each variable has one number, in its first row, and 0 if no value is missing. The rows `Missing` and
    the notes with the number of missing values are then left out. The percentages do not change.

`sort`
:   Order of the categories. By default, it is [the order of the
    values](../guide/order.md#set-the-order-of-the-values).

    - `"subjects"`: most subjects first, over all groups.
    - `"events"`: most rows of the data first, if a subject can have several.
    - `"alphabet"`: alphabetical.
    - `"sum"`: the largest sum first. Requires `sum_of`.
    - The name of one of your groups, for example `"Placebo"`: most subjects in this group first. `"Total"`
      and the names in `pool` work too.
    - The name of a numeric column of your data: the smallest value first. If the rows of a category have
      several values, the smallest one counts.
    - A list of these, for example `["Placebo", "alphabet"]`: the second rule breaks ties of the first.
    - A dictionary with a rule for each column, for example `{"RACE": "subjects"}`.

    If `levels` names a column too, only the dictionary sorts it: `levels` then gives the names, and `sort`
    the order. `sort="subjects"` for such a column raises an error.

`ascending`
:   Direction of `sort`, as in pandas. By default, each value of `sort` has the direction described
    above.

    - `True`: smallest number first, or A to Z.
    - `False`: largest number first, or Z to A.
    - A list with one value for each rule, if `sort` is a list: `sort=["Placebo", "alphabet"],
      ascending=[True, True]`.
    - A dictionary with the same columns, if `sort` is a dictionary, for example
      `{"RACE": True}`.

    The row for missing values stays at the bottom. Requires `sort`.


`at_least`
:   Shows only categories that reach this frequency in at least one group: a percent, for example
    `at_least="5%"`, or a number of subjects, for example `at_least=10`. A fraction such as `0.05` is not
    possible. The columns of `total` and `pool` are not considered, and rows of `flags` are always shown.
    The other percentages do not change. A note states the limit.

`others`
:   Label of a row that combines the categories excluded by `at_least`, so that the rows still add
    up to 100%: `others="Other"`. Requires `at_least`.

`sum_of`
:   Column to add up, such as a cost or a number of days: `sum_of="cost"`. Each row then shows the
    sum of this column and its percent of the total. To choose the cell, use `"sum"` and `"percent
    of sum"` in [`.stats()`](stats.md). Rows without an amount are left out of the sums, and a note
    counts them. Not available together with `weights`.

`unit`
:   What one row of `data` is, if you want to summarize all rows and not one row for each subject, in
    a word of your own, for example `unit="events"`. The mean, n and the percentages then refer to the
    rows, here the events, and N in the heading stays the number of subjects. Requires `id`. The word
    is used in the notes.

    Not available together with `.compare()` and `.p_values()` if a subject has several rows,
    because the rows of one subject are not independent.

`across`
:   Places statistics or categories in columns of their own below each group. By default, everything
    is in rows.

    - `"stats"`: one column for each statistic, such as n, mean and SD. Choose them with
      [`.stats()`](stats.md).
    - `"levels"`: one column for each category, such as women and men. All `columns` must be
      categories.

`labels`
:   Labels for your columns: `labels={"AGE": "Age (years)"}`. One dictionary can serve all tables,
    because names that a table does not use are ignored. A label in `columns` takes precedence. An empty
    label in `labels` counts as no label. An empty label in `columns`, for example `{"AGE": ""}`,
    leaves out the row with the name.

    You do not need `labels` if the data frame has its labels in `data.attrs["labels"]`. [Where
    labels come from](../guide/names.md).

`id`
:   Column that identifies the subject. Required in two cases:

    - A subject has several rows. The table then counts subjects, not rows.
    - You use `out_of`.

`out_of`
:   Data frame with all subjects, one row each. Use it if `data` does not contain every subject, or
    does not contain the groups. N and the groups are then taken from this data frame. Both data
    frames need the `id` column.

    For several tables of the same study, define the subjects once with
    [`ts.subject_data`](subject_data.md).

`weights`
:   Column with the survey weight of each row, that is, how many people it represents. The results
    then estimate the whole population. `n_unweighted` in `.stats()` gives the number of rows.

    Select rows with `where` instead of filtering the data frame first, because the standard errors
    need the full sample.

`strata`
:   Column with the survey strata: the parts of the population that were sampled separately. It
    affects intervals and p-values, not the estimates.

`clusters`
:   Column with the primary sampling units of a survey, such as schools or towns. People of one
    cluster are often alike, so the intervals usually become wider.

`confidence`
:   Confidence level of the intervals, between 0 and 1: `confidence=0.90` gives 90% intervals. It
    has an effect only if the table shows an interval, for example with `.stats("mean (ci)")`.

## Examples

`adsl` contains the subjects of a public CDISC study. `lung` contains the patients of a
published study in lung cancer. Both have one row for each subject.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
lung = pd.read_csv("data/lung.csv")
```

### Choose the columns

A numeric column shows its mean and median. A category shows the number and percent of subjects.

```python
ts.summary(adsl, ["AGE", "SEX"])
```

A dictionary sets the row labels:

```python
ts.summary(adsl, {"AGE": "Age (years)", "SEX": "Sex"})
```

By default, all columns are used. A column in which nearly every value is different, such as the
subject id, is left out, and a note says so.

```python
ts.summary(adsl[["USUBJID", "AGE", "RACE"]])
```

A column with only `True` and `False` gives a single row. A date shows the median, the first
and the last date:

```python
visits = pd.DataFrame({
    "allergy": [True, False, False, True],
    "first visit": pd.to_datetime(
        ["2024-03-01", "2024-03-15", "2024-04-02", "2024-05-20"]
    ),
})
ts.summary(visits, ["allergy", "first visit"])
```

### `by=`: a column for each group

```python
ts.summary(adsl, {"AGE": "Age (years)", "SEX": "Sex"}, by="TRT01A")
```

Two columns give two levels of headings:

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by=["TRT01A", "SEX"])
```

### `flags=`: count conditions

The key is the row label, the value the condition:

```python
ts.summary(
    adsl, {"AGE": "Age (years)"}, by="TRT01A", flags={"Older than 75": {"AGE": ">75"}}
)
```

A table can also consist of flags only. A list means "one of these values". If you name two columns,
both conditions must be true:

```python
ts.summary(
    adsl,
    by="TRT01A",
    flags={
        "Black or American Indian": {"RACE": ["Black", "American Indian"]},
        "Women from 65 to 74": {"SEX": "F", "AGE": ">=65, <75"},
    },
)
```

`None` means an empty cell:

```python
ts.summary(lung, by="sex", flags={"Weight loss not known": {"weight_loss": None}})
```

The weight loss of 14 patients is not known. They do not belong to 100%:

```python
lost = {"Lost more than 10 pounds": {"weight_loss": ">10"}}
ts.summary(lung, by="sex", flags=lost).stats(categories="n/N (%)")
```

With `percent_of="group"` they do:

```python
ts.summary(lung, by="sex", flags=lost, percent_of="group").stats(categories="n/N (%)")
```

### `where=`: select rows

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by="TRT01A", where={"EFFFL": "Y"})
```

Conditions are written as in `flags`:

```python
ts.summary(
    adsl,
    {"AGE": "Age (years)"},
    by="TRT01A",
    where={"SEX": "F", "AGE": ">=65"},
)
```

### `levels=`: order, names and combined values

A list sets the order:

```python
ts.summary(adsl, {"SEX": "Sex"}, by="TRT01A", levels={"SEX": ["M", "F"]})
```

A dictionary also renames the values. The new name comes first, then the value in the data:

```python
ts.summary(
    adsl, {"SEX": "Sex"}, by="TRT01A", levels={"SEX": {"Women": "F", "Men": "M"}}
)
```

A list on the right combines several values:

```python
race = {"RACE": {"White": "White", "Another": ["Black", "American Indian"]}}
ts.summary(adsl, {"RACE": "Race"}, by="TRT01A", levels=race)
```

A value that no subject has is shown with a count of 0:

```python
race = {"RACE": ["White", "Black", "American Indian", "Asian"]}
ts.summary(adsl, {"RACE": "Race"}, by="TRT01A", levels=race)
```

`levels` also applies to the groups:

```python
doses = {"TRT01A": {"81 mg": "High Dose", "54 mg": "Low Dose", "Placebo": "Placebo"}}
ts.summary(adsl, {"AGE": "Age (years)"}, by="TRT01A", levels=doses)
```

A numeric column becomes a category if you name its values. The ECOG score describes how well a
patient can carry out daily activities, from 0 (fully active) to 4 (bedridden):

```python
ecog = {"ecog": [0, 1, 2, 3]}
ts.summary(lung, {"ecog": "ECOG score"}, by="sex", levels=ecog)
```

Comparisons make categories of a number. `range(60, 70)` means from 60 to below 70, and `None` an empty
cell:

```python
ts.summary(
    lung,
    {"age": "Age (years)", "weight_loss": "Weight loss (pounds)"},
    by="sex",
    levels={
        "age": {"Below 60": "<60", "60 to 69": range(60, 70), "70 or older": ">=70"},
        "weight_loss": {"None or gained": "<=0", "Lost weight": ">0", "Not known": None},
    },
)
```

### `percent_of=`: choose the denominator

`DCSREAS` is the reason for discontinuation, and is empty for subjects who completed the study.
With `"known"`, the default, the denominator is the number of subjects with a value:

```python
ts.summary(adsl, {"DCSREAS": "Reason for discontinuation"}, by="TRT01A", percent_of="known")
```

With `"group"`, the denominator is the number of subjects in the group:

```python
ts.summary(adsl, {"DCSREAS": "Reason for discontinuation"}, by="TRT01A", percent_of="group")
```

With `"row"`, it is the number of subjects in the row, so the groups of a row add up to 100%:

```python
ts.summary(lung, {"ecog": "ECOG score"}, by="sex", levels=ecog, percent_of="row")
```

### `known=`: show the number of subjects with a value

```python
ts.summary(lung, {"ecog": "ECOG score"}, by="sex", levels=ecog, known=True)
```

### `missing=`: show missing values

Subjects without a value are counted in a row labeled `Missing`. Set another label:

```python
ts.summary(
    adsl,
    {"DCSREAS": "Reason for discontinuation"},
    by="TRT01A",
    missing="Stayed to the end",
)
```

A numeric column has no such row, only a note. `True` prints the row for it too, if the table does not show
`n`:

```python
ts.summary(lung, {"weight_loss": "Weight loss (pounds)"}, by="sex", missing=True).stats(
    "mean (sd)"
)
```

`False` removes the row of the categories. A note then gives the number of missing values:

```python
ts.summary(lung, {"ecog": "ECOG score"}, by="sex", levels=ecog, missing=False)
```

### `missing_column=`: missing values in a column

```python
few = {"age": "Age (years)", "ecog": "ECOG score", "meal_calories": "Calories at meals"}
ts.summary(lung, few, by="sex", levels=ecog, missing_column=True).stats("mean (sd)")
```

With your own heading:

```python
ts.summary(lung, few, by="sex", levels=ecog, missing_column="Missing, n").stats(
    "median (q1, q3)"
)
```

### `sort=`: sort the categories

```python
ts.summary(adsl, {"RACE": "Race"}, by="TRT01A", sort="subjects")
```

A dictionary sets the order of each column separately:

```python
ts.summary(
    adsl,
    {"RACE": "Race", "DCSREAS": "Reason for discontinuation"},
    by="TRT01A",
    sort={"RACE": "alphabet", "DCSREAS": "Placebo"},
)
```

Together with `levels`, the dictionary keeps the new names and sorts the rows:

```python
ts.summary(
    adsl,
    {"RACE": "Race"},
    by="TRT01A",
    levels={"RACE": {"Black": "Black", "White": "White", "Native American": "American Indian"}},
    sort={"RACE": "High Dose"},
)
```

### `ascending=`: the other direction

`ascending=True` puts the category with the fewest subjects first:

```python
ts.summary(
    adsl,
    {"DCSREAS": "Reason for discontinuation"},
    by="TRT01A",
    sort="subjects",
    ascending=True,
)
```

### `at_least=` and `others=`: combine rare categories

`at_least="10%"` hides the categories below 10% in all groups. `others` adds a row that combines
them, so that no subject is lost:

```python
ts.summary(
    adsl,
    {"DCSREAS": "Reason for discontinuation"},
    by="TRT01A",
    sort="subjects",
    at_least="10%",
    others="Other reasons",
)
```

### `cumulative n` and `cumulative percent`: cumulative counts

`cumulative n` is the count of a row and of all rows above it, and `cumulative percent` is the
corresponding percent. `cumulative %` means the same. With `across="stats"`, each statistic has
its own column, as in the output of PROC FREQ in SAS:

```python
ts.summary(lung, {"ecog": "ECOG score"}, levels=ecog, across="stats").stats(
    categories=["n", "%", "cumulative n", "cumulative %"]
)
```

For an ordered category, the cumulative count is the number of subjects with at most this value,
here an ECOG score of 1 or less, or of 2 or less. For other categories, use `sort="subjects"`,
so that the most frequent ones come first.

The row `Missing` is not included. With `percent_of="group"` it is, as with the option `MISSING`
in PROC FREQ:

```python
ts.summary(
    lung, {"ecog": "ECOG score"}, levels=ecog, across="stats", percent_of="group"
).stats(categories=["n", "%", "cumulative n", "cumulative %"])
```

### `sum_of=`: add up an amount

`sum` is the total of the column in `sum_of` for this row, and `percent of sum` its share of the
overall total:

```python
visits = pd.DataFrame({
    "reason": ["Check", "Accident", "Check", "Surgery", "Accident", "Check"],
    "cost": [80, 450, 95, 3200, 610, 75],
})
ts.summary(
    visits, {"reason": "Reason"}, sum_of="cost", sort="sum", across="stats"
).stats(categories=["n", "sum", "percent of sum"])
```

### `unit=`: summarize events and not subjects

A summary needs one value for each subject. If each row is an event of its own, name the unit. The
statistics then refer to all events, and N in the heading stays the number of subjects:

```python
events = pd.DataFrame({
    "patient": [1, 1, 2, 4, 4, 4],
    "days": [3, 12, 5, 1, 2, 9],
    "outcome": ["Recovered", "Recovered", "Ongoing", "Recovered", "Recovered", "Ongoing"],
})
patients = pd.DataFrame({"patient": [1, 2, 3, 4], "arm": ["Placebo", "Placebo", "Drug", "Drug"]})
ts.summary(
    events, {"days": "Duration (days)", "outcome": "Outcome"},
    id="patient", by="arm", out_of=patients, unit="events",
)
```

### `within=`: one block for each value

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by="TRT01A", within="SEX")
```

Two columns give nested blocks:

```python
ts.summary(
    lung,
    {"age": "Age (years)"},
    within=["sex", "died"],
    levels={"died": {"Alive": 0, "Died": 1}},
).stats("mean (sd)")
```

### `across=`: compare columns side by side

With `"stats"`, each statistic has its own column:

```python
ts.summary(
    adsl,
    {"AGE": "Age (years)", "BMIBL": "Body mass index"},
    by="TRT01A",
    across="stats",
).stats(["n", "mean", "sd"])
```

With `within`, there is one row for each value:

```python
ts.summary(adsl, {"AGE": "Age (years)"}, within="TRT01A", across="stats").stats(
    ["n", "mean", "sd", "median", "min", "max"]
)
```

With `"levels"`, each category has its own column:

```python
ts.summary(
    adsl,
    {"SEX": "Sex"},
    by="TRT01A",
    across="levels",
    levels={"SEX": {"Women": "F", "Men": "M"}},
)
```

### `pool=`: add a combined group

```python
ts.summary(
    adsl,
    {"AGE": "Age (years)"},
    by="TRT01A",
    pool={"Any dose": ["Low Dose", "High Dose"]},
)
```

### `total=`: add a total column

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by="TRT01A", total=True)
```

With your own label:

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by="TRT01A", total="All patients")
```

### `labels=`: label the columns

One dictionary can serve all of your tables. Each table uses the labels it needs:

```python
names = {"AGE": "Age (years)", "SEX": "Sex", "WEIGHTBL": "Weight (kg)"}
ts.summary(adsl, ["AGE", "SEX"], by="TRT01A", labels=names)
```

### `confidence=`: the confidence level

By default, confidence intervals have a confidence level of 95%:

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by="TRT01A", confidence=0.90).stats(
    "mean (ci)"
)
```

### `id`: several rows for each subject

`chicks` contains the weight of each chick on several days, so a chick has several rows. With
`id`, the N in the heading is the number of chicks, not of rows:

```python
chicks = pd.read_csv("data/chicks.csv")
ts.summary(
    chicks,
    {"weight": "Weight (g)"},
    id="chick",
    by="diet",
    within="day",
    where={"day": [0, 20]},
).stats(["n", "mean (sd)"])
```

### `out_of=`: subjects from another data frame

`advs` contains the vital signs at each visit, but not the treatment. `out_of` is the data
frame with all subjects, and `id` the column that both data frames have. `within` gives each vital sign a
block. N is the number of all subjects, and n the number with a value at Week 24:

```python
advs = pd.read_csv("data/advs.csv")
ts.summary(
    advs,
    {"AVAL": "Value at week 24"},
    id="USUBJID",
    out_of=adsl,
    by="TRT01A",
    within="PARAM",
    where={"AVISIT": "Week 24"},
)
```

### `weights=`, `strata=`, `clusters=`: survey data

In survey data, each row represents many people. `weights` is the column with their number:

```python
survey = pd.DataFrame({
    "region": ["North"] * 6 + ["South"] * 6,
    "town": [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6],
    "stands_for": [50, 50, 80, 80, 60, 60, 500, 500, 420, 420, 450, 450],
    "sleep": [7.5, 6.0, 8.0, 6.5, 7.0, 5.5, 8.0, 7.0, 6.5, 6.0, 7.5, 7.0],
})
sleep = {"sleep": "Hours of sleep"}
ts.summary(survey, sleep, weights="stands_for").stats(["mean (ci)", "n_unweighted"])
```

`strata` is the column with the strata of the sampling design. It changes the confidence
interval, not the mean:

```python
ts.summary(survey, sleep, weights="stands_for", strata="region").stats("mean (ci)")
```

`clusters` is the column with the units that were sampled first, here the towns:

```python
ts.summary(survey, sleep, weights="stands_for", strata="region", clusters="town").stats(
    "mean (ci)"
)
```

### Polars

A Polars data frame works in the same way:

```python
import polars as pl

ts.summary(pl.read_csv("data/adsl.csv"), {"AGE": "Age (years)"}, by="TRT01A")
```

### Errors

A column that does not exist. The message suggests the closest name:

```{.python .error}
ts.summary(adsl, ["WEIGHT"], by="TRT01A")
```

In `levels`, the new name comes first. The reverse order raises an error:

```{.python .error}
ts.summary(adsl, ["SEX"], levels={"SEX": {"F": "Women", "M": "Men"}})
```
