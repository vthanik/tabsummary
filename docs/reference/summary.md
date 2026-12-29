{{signature}}

## See also

| | |
|---|---|
| [`Result.stats`](stats.md) | Choose the statistics |
| [`Result.precision`](precision.md) | Choose the decimals |
| [`Result.compare`](compare.md), [`Result.p_values`](p_values.md) | Compare the groups |
| [`subject_data`](subject_data.md) | Say once who the subjects are, for many tables |
| [Describe groups](../guide/describe.md) | The guide to it |

## Parameters

`data`
:   The table that you want to describe, from pandas or Polars. It has one row for each person. If a
    person has several rows, also write `id=`.

`columns`
:   The columns to describe. Each one gets its own rows, in the order that you write.

    - A list, `["AGE", "SEX"]`: the text in the table is the label of the column, or its name if
      there is no label.
    - A dictionary, `{"AGE": "Age (years)"}`: the name in your data stands first, your text second.
    - Nothing: every column. The number of the person, and a text that differs in nearly every row,
      are left out, and a note says so.

    Numbers get n, mean (SD), median, and min and max. Texts are counted with a percent. Change this
    with [`.stats()`](stats.md). A number becomes a category if you name its values in `levels=`.

`by`
:   The column that holds the groups, for example the treatment. Each of its values becomes one
    column of the table, with N above it.

    - One name: `by="TRT01A"`.
    - Two names, `by=["TRT01A", "SEX"]`: two headings, the first one above the second.

    If you leave it out, the table has one column with everybody.

`flags`
:   Lines that count how many people fulfil a condition. Your text stands first, then the condition:
    `flags={"Older than 75": {"AGE": ">75"}}`.

    What you can write as a condition:

    - One value: `{"SEX": "F"}`.
    - One of several values: `{"RACE": ["Black", "Asian"]}`.
    - A rule for numbers with `>`, `>=`, `<` or `<=`: `{"AGE": ">=65"}`. Two rules together:
      `{"AGE": ">=65, <75"}`.
    - An empty cell: `{"WEIGHT": None}`.

    With two columns in one condition, both must be true.

`where`
:   Which rows of your data are used, for example only one population: `where={"EFFFL": "Y"}`. The
    conditions are those of `flags=`. N in the heading counts only these people. If you leave it
    out, all rows are used.

    With `out_of=` it picks only the rows of `data`, for example one visit. N then stays everybody
    in the other table.

`within`
:   Repeats all rows for each value of this column, with the value as a heading. `within="SEX"`
    makes a block for women and one for men. A list, `["COUNTRY", "SEX"]`, makes blocks inside
    blocks.

    The difference to `by=`: the values of `by=` stand beside each other, those of `within=` below
    each other.

`levels`
:   The order and the names of values. It works for the rows, for the groups in `by=` and for the
    blocks in `within=`. The name of the column stands first, then one of these:

    - A list gives the order: `{"SEX": ["M", "F"]}`.
    - A dictionary also gives new names. Your text stands first, the value in your data second:
      `{"SEX": {"Women": "F", "Men": "M"}}`.
    - A list as the value joins values:
      `{"RACE": {"White": "White", "Another": ["Black", "Asian"]}}`.

    A value that you name always prints, with 0 if nobody has it. A value that you do not name is
    left out, and a note counts it. If you write nothing, the order comes from the data. [How it is
    found](../guide/order.md#put-the-values-in-your-order).

`pool`
:   One more column for groups that you join: `pool={"Any dose": ["Low Dose", "High Dose"]}`. The
    single groups stay. Use `levels=` if you want the joined column only.

`total`
:   One more column with everybody, at the right side.

    - `True`: the heading is "Total".
    - A text: your own heading, `total="All patients"`.
    - `False`: no such column.

`percent_of`
:   Who counts as 100%.

    - `"known"`: everybody in the group with a value. Empty values are not part of it.
    - `"group"`: everybody in the group. This is the N in the heading.
    - `"row"`: everybody in the line, so the groups of one line add up to 100%.

    An example: 80 of 100 people answered, and 40 said yes. That is 50% with `"known"` and 40% with
    `"group"`. A note below the table says so for `"row"`, and for `"known"` if there are empty
    values.

`missing`
:   Empty values are counted in a line of their own below the other lines. It appears only if there
    are empty values.

    - A text is the name of the line: `missing="Not known"`.
    - `False`: no line. A note below the table then counts the empty values.

    The line has a percent if the empty values belong to the 100%: with `percent_of="group"` and
    `"row"`.

    A column of numbers has this line only if the table does not show n, because n already tells it.
    The lines of `flags=` never have one.

`sort`
:   The order of the lines of a category. If you write nothing, it is [the order of the
    values](../guide/order.md#put-the-values-in-your-order).

    - `"subjects"`: the line with the most people first, counted over all groups.
    - The name of a group, `"Placebo"`: most people in this group first.
    - `"alphabet"`: from A to Z.
    - `"events"`: most rows of the data first, if a person can have several.
    - `"sum"`: the largest sum first. It needs `sum_of=`.
    - The name of a column with numbers: the smallest first.
    - A dictionary, `{"RACE": "subjects"}`: a rule for each column.

    A column in `levels=` keeps the order that you wrote there, unless the dictionary names it.

`at_least`
:   Shows only the lines of a category that are frequent enough in one group or more:
    `at_least="5%"`, or a whole number of people, `at_least=10`. A note below the table says the
    limit. The percent of the other lines does not change.

`others`
:   One line for everything that `at_least=` leaves out: `others="Other"`. Your text is the name of
    the line. So the lines still add up to 100%. It needs `at_least=`.

`sum_of`
:   A column with an amount, such as a cost or a number of days: `sum_of="cost"`. Each line then
    shows the sum of this column, and its part of the whole sum. Use `"sum"` and `"percent of sum"`
    in [`.stats()`](stats.md) to choose the cell. Rows without an amount are not in the sums, and a
    note counts them. It does not work with `weights=`.

`across`
:   What stands side by side below each group. If you leave it out, everything stands below each
    other.

    - `"stats"`: each statistic has its own column, such as n, mean and SD. Choose them with
      [`.stats()`](stats.md).
    - `"levels"`: each value of a category has its own column, such as women and men. It works only
      for categories, not for numbers.

`labels`
:   The names of your columns as the reader sees them: `labels={"AGE": "Age (years)"}`. One
    dictionary can serve all your tables, because each table takes only what it needs. A text in
    `columns` wins over it.

    You do not need it if your table has labels already, in `data.attrs["labels"]`. [Where they come
    from](../guide/names.md).

`id`
:   The column that names the person. You need it in two cases:

    - One person has several rows. N then counts people and not rows.
    - You use `out_of=`.

`out_of`
:   The table with all people, if `data` holds only some of them or does not know their group. N and
    the groups in `by=` come from this table. Both tables must have the column that you name in
    `id=`.

    If you make several tables of the same study, write this once with
    [`ts.subject_data`](subject_data.md).

`weights`
:   Only for a survey, where one row stands for many people. Name the column that says for how many.
    All numbers of the table are then for the whole country and not for those who were asked.
    `n_unweighted` in `.stats()` counts the rows.

    Pick rows with `where=` and do not cut the data before. The intervals need to know everybody who
    was asked.

`strata`
:   Only for a survey: the column with the parts of the country, or other groups, from which people
    were drawn separately. It changes the intervals and p-values, not the mean.

`clusters`
:   Only for a survey: the column with what was drawn first, such as schools or towns. People of one
    town are often alike, so the intervals get wider.

`confidence`
:   How sure the intervals are, as a number between 0 and 1. `0.90` gives a 90% interval. It has an
    effect only if the table shows an interval, for example with `.stats("mean (ci)")`.

## Examples

`adsl` has one row for each patient of a public CDISC study. `lung` has one row for each patient of
a published study in lung cancer.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
lung = pd.read_csv("data/lung.csv")
```

### Name the columns

Numbers get a mean and a median. Categories are counted, with a percent.

```python
ts.summary(adsl, ["AGE", "SEX"])
```

With a dictionary you write the text for the reader:

```python
ts.summary(adsl, {"AGE": "Age (years)", "SEX": "Sex"})
```

Without names, you get all columns. A text that differs in nearly every row, such as the number of
the patient here, is left out, and the note says so.

```python
ts.summary(adsl[["USUBJID", "AGE", "RACE"]])
```

A column with only `True` and `False` gives one line. Dates get the first and the last one:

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

Two columns give two headings, one above the other:

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by=["TRT01A", "SEX"])
```

### `flags=`: count a condition

Your text stands first, then what must be true:

```python
ts.summary(
    adsl, {"AGE": "Age (years)"}, by="TRT01A", flags={"Older than 75": {"AGE": ">75"}}
)
```

A table can also have only such lines.

A list means "one of these". With two columns, both must be true:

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

### `where=`: only some rows

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by="TRT01A", where={"EFFFL": "Y"})
```

The rules are those of `flags=`:

```python
ts.summary(
    adsl,
    {"AGE": "Age (years)"},
    by="TRT01A",
    where={"SEX": "F", "AGE": ">=65"},
)
```

### `levels=`: order, names and joined values

A list gives the order:

```python
ts.summary(adsl, {"SEX": "Sex"}, by="TRT01A", levels={"SEX": ["M", "F"]})
```

A dictionary also gives new names. The new name stands first, the value of your data second:

```python
ts.summary(
    adsl, {"SEX": "Sex"}, by="TRT01A", levels={"SEX": {"Women": "F", "Men": "M"}}
)
```

A list as the value joins values:

```python
race = {"RACE": {"White": "White", "Another": ["Black", "American Indian"]}}
ts.summary(adsl, {"RACE": "Race"}, by="TRT01A", levels=race)
```

A value that nobody has prints with 0:

```python
race = {"RACE": ["White", "Black", "American Indian", "Asian"]}
ts.summary(adsl, {"RACE": "Race"}, by="TRT01A", levels=race)
```

It works for the groups too:

```python
doses = {"TRT01A": {"81 mg": "High Dose", "54 mg": "Low Dose", "Placebo": "Placebo"}}
ts.summary(adsl, {"AGE": "Age (years)"}, by="TRT01A", levels=doses)
```

A number becomes a category if you name its values. The ECOG score says how well a patient can live
the daily life, from 0 (no problems) to 4 (always in bed):

```python
ecog = {"ecog": [0, 1, 2, 3]}
ts.summary(lung, {"ecog": "ECOG score"}, by="sex", levels=ecog)
```

### `percent_of=`: what 100% is

`DCSREAS` is the reason why a patient left the study. It is empty for those who stayed to the end.
With `"known"`, 100% is everybody with a value. This is also what you get if you write nothing.

```python
ts.summary(adsl, {"DCSREAS": "Reason to stop"}, by="TRT01A", percent_of="known")
```

With `"group"`, 100% is everybody in the group:

```python
ts.summary(adsl, {"DCSREAS": "Reason to stop"}, by="TRT01A", percent_of="group")
```

With `"row"`, 100% is everybody in the line. The groups of a line add up to 100%:

```python
ts.summary(lung, {"ecog": "ECOG score"}, by="sex", levels=ecog, percent_of="row")
```

### `missing=`: the line for empty values

If a value is empty, a line with the name "Missing" counts it. Give the line another name:

```python
ts.summary(
    adsl,
    {"DCSREAS": "Reason to stop"},
    by="TRT01A",
    missing="Stayed to the end",
)
```

Or leave it out. A note then counts the empty values:

```python
ts.summary(lung, {"ecog": "ECOG score"}, by="sex", levels=ecog, missing=False)
```

### `sort=`: the most frequent first

```python
ts.summary(adsl, {"RACE": "Race"}, by="TRT01A", sort="subjects")
```

A dictionary gives each column its own rule:

```python
ts.summary(
    adsl,
    {"RACE": "Race", "DCSREAS": "Reason to stop"},
    by="TRT01A",
    sort={"RACE": "alphabet", "DCSREAS": "Placebo"},
)
```

### `at_least=` and `others=`: only the frequent lines

`at_least="10%"` leaves out the lines with less than 10% in every group. `others=` puts them
together into one line, so nobody is lost:

```python
ts.summary(
    adsl,
    {"DCSREAS": "Reason to stop"},
    by="TRT01A",
    sort="subjects",
    at_least="10%",
    others="Another reason",
)
```

### `cumulative n` and `cumulative percent`: the numbers added up

`cumulative n` is the count of a line and of all lines above it. `cumulative percent` is the same
for the percent, so the last line has 100%. You can also write `cumulative %`. With
`across="stats"` each number has its own column. This is the table that PROC FREQ of SAS prints:

```python
ts.summary(lung, {"ecog": "ECOG score"}, levels=ecog, across="stats").stats(
    categories=["n", "%", "cumulative n", "cumulative %"]
)
```

Here the column says how many patients have an ECOG score of 1 or less, or of 2 or less. If the
values have no order of their own, `sort="subjects"` puts the most frequent first, and the column
says how much the first two or three cover.

The line "Missing" stays outside. `percent_of="group"` takes it in. It is the option `MISSING` of
PROC FREQ:

```python
ts.summary(
    lung, {"ecog": "ECOG score"}, levels=ecog, across="stats", percent_of="group"
).stats(categories=["n", "%", "cumulative n", "cumulative %"])
```

### `sum_of=`: add up an amount

`sum` is the total of a column in this line, and `percent of sum` its part of the whole:

```python
visits = pd.DataFrame({
    "reason": ["Check", "Accident", "Check", "Surgery", "Accident", "Check"],
    "cost": [80, 450, 95, 3200, 610, 75],
})
ts.summary(
    visits, {"reason": "Reason"}, sum_of="cost", sort="sum", across="stats"
).stats(categories=["n", "sum", "percent of sum"])
```

### `within=`: a block for each value

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by="TRT01A", within="SEX")
```

Two columns make blocks inside blocks:

```python
ts.summary(
    lung,
    {"age": "Age (years)"},
    within=["sex", "died"],
    levels={"died": {"Alive": 0, "Died": 1}},
).stats("mean (sd)")
```

### `across=`: what stands beside the groups

With `"stats"`, each statistic has its own column:

```python
ts.summary(
    adsl,
    {"AGE": "Age (years)", "BMIBL": "Body mass index"},
    by="TRT01A",
    across="stats",
).stats(["n", "mean", "sd"])
```

With `within=` you get a line for each value:

```python
ts.summary(adsl, {"AGE": "Age (years)"}, within="TRT01A", across="stats").stats(
    ["n", "mean", "sd", "median", "min", "max"]
)
```

With `"levels"`, each value of a category has its own column:

```python
ts.summary(
    adsl,
    {"SEX": "Sex"},
    by="TRT01A",
    across="levels",
    levels={"SEX": {"Women": "F", "Men": "M"}},
)
```

### `pool=`: one more column for joined groups

```python
ts.summary(
    adsl,
    {"AGE": "Age (years)"},
    by="TRT01A",
    pool={"Any dose": ["Low Dose", "High Dose"]},
)
```

### `total=`: a column with everybody

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by="TRT01A", total=True)
```

With your own heading:

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by="TRT01A", total="All patients")
```

### `labels=`: names for your columns

One dictionary can hold the names for all your tables. A table takes what it needs:

```python
names = {"AGE": "Age (years)", "SEX": "Sex", "WEIGHTBL": "Weight (kg)"}
ts.summary(adsl, ["AGE", "SEX"], by="TRT01A", labels=names)
```

### `confidence=`: how sure an interval is

A confidence interval (CI) is the range where the true mean probably lies. It is a 95% interval if
you write nothing.

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by="TRT01A", confidence=0.90).stats(
    "mean (ci)"
)
```

### `id`: several rows for one subject

`chicks` has the weight of each chick on many days, so one chick has many rows. With `id=` the N in
the heading counts chicks and not rows:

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

### `out_of=`: the subjects are in another table

`advs` has the blood pressure at each visit, but not the treatment. `out_of=` names the table with
all subjects, and `id=` the column that both tables have. N counts all of them, and n those with a
value at Week 24:

```python
advs = pd.read_csv("data/advs.csv")
ts.summary(
    advs,
    {"AVAL": "Systolic blood pressure (mmHg)"},
    id="USUBJID",
    out_of=adsl,
    by="TRT01A",
    where={"PARAMCD": "SYSBP", "AVISIT": "Week 24"},
)
```

### `weights=`, `strata=`, `clusters=`: a survey

In a survey each row stands for many people. `weights=` names the column that says for how many:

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

`strata=` names the parts of the country from which people were drawn separately. It changes the
interval, not the mean:

```python
ts.summary(survey, sleep, weights="stands_for", strata="region").stats("mean (ci)")
```

`clusters=` names what was drawn first, here the towns:

```python
ts.summary(survey, sleep, weights="stands_for", strata="region", clusters="town").stats(
    "mean (ci)"
)
```

### Polars

A table of Polars works in the same way:

```python
import polars as pl

ts.summary(pl.read_csv("data/adsl.csv"), {"AGE": "Age (years)"}, by="TRT01A")
```

### When something is wrong

A name that is not in your data stops, and the message shows the nearest one:

```{.python .error}
ts.summary(adsl, ["WEIGHT"], by="TRT01A")
```

In `levels=` your text stands first. The other way round stops too:

```{.python .error}
ts.summary(adsl, ["SEX"], levels={"SEX": {"F": "Women", "M": "Men"}})
```
