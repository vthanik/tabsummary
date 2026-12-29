{{signature}}

## See also

| | |
|---|---|
| [`summary`](summary.md) | Describe the subjects once, not at each visit |
| [`crosstab`](crosstab.md) | From one category to another, such as a laboratory shift |
| [`Result.compare`](compare.md), [`Result.p_values`](p_values.md) | Compare the groups at each visit |
| [`plot.means`](plot/means.md) | The means as a figure |
| [Values over time](../guide/over-time.md) | The guide to it |

## Parameters

`data`
:   The table with the values, from pandas or Polars. It has one row for each person and visit. If
    there are several tests or scores in it, pick one with `where=`, or make a block for each with
    `within=`.

    After [`ts.subject_data`](subject_data.md) this table does not need the treatment. It is found
    through the column that names the person.

`columns`
:   What you want to describe at each visit.

    - One name: `"AVAL"`.
    - A list, `["AVAL", "CHG"]`: the text in the table is the label of the column, or its name if
      there is no label.
    - A dictionary, `{"AVAL": "Value", "CHG": "Change"}`: the name in your data stands first, your
      text second.

    Numbers get n, mean (SD), median, and min and max. Texts are counted with a percent. Change this
    with [`.stats()`](stats.md). A number becomes a category if you name its values in `levels=`.

    The package does not calculate a change. It must be a column of your data. If the value stands
    first and its change after it, both print with the same decimals.

`time`
:   The column with the visits or the times. Each of its values becomes one part of the table.

    - A column of names, `time="AVISIT"`. If your data also have a number column with the same name
      and an N at the end, here `AVISITN`, the visits follow it. If not, they go from A to Z, but
      with Week 8 before Week 16.
    - A column of numbers, `time="day"`: the smallest number stands first.
    - Two columns, `time=["AVISIT", "ATPT"]`: the visit, and below it the time points of this visit,
      such as before and after the dose.

    A person can have only one value at each time. If there are two, the call stops.

`by`
:   The column that holds the groups, for example the treatment. Each of its values becomes one
    column of the table, with N above it.

    - One name: `by="TRT01A"`.
    - Two names, `by=["TRT01A", "SEX"]`: two headings, the first one above the second.

    N counts all people of the group, also those without a value at a visit. If you leave `by=` out,
    the table has one column with everybody, or the groups that you named in `ts.subject_data`.

`id`
:   The column that names the person, `id="USUBJID"`. You always need it, because each person has
    several rows. Only after `ts.subject_data` you can leave it out: there it is known already. Then
    write it only if this table calls the person something else.

`out_of`
:   The table with all people, one row for each. Take it if `data` does not hold everybody, or does
    not know the group. N and the groups in `by=` come from this table. Both tables must have the
    column that you name in `id=`.

    If you make several tables of the same study, write this once with
    [`ts.subject_data`](subject_data.md).

`within`
:   Repeats all visits for each value of this column, with the value as a heading.

    - A column of this table: `within="PARAM"` makes a block for each laboratory test.
    - A column of the people: `within="SEX"` makes a block for women and one for men. 100% and the
      line "Missing" then count only the people of the block. N in the heading stays the whole
      group.
    - A list, `within=["SEX", "PARAM"]`: blocks inside blocks.

    The difference to `by=`: the values of `by=` stand beside each other, those of `within=` below
    each other.

`where`
:   Which rows of `data` are used. The column stands first, then what must be true:

    - One value: `{"PARAMCD": "SYSBP"}`.
    - One of several values: `{"PARAMCD": ["SYSBP", "DIABP"]}`.
    - A rule for numbers with `>`, `>=`, `<` or `<=`: `{"AVISITN": ">1"}`. Two rules together:
      `{"AVAL": ">=100, <140"}`.
    - An empty cell: `{"CHG": None}`.

    With two columns, both must be true. After `ts.subject_data`, a column of the people such as the
    sex does not belong here. Write it in the `where=` of `ts.subject_data`.

`levels`
:   The order and the names of values. It works for the visits in `time=`, for texts in `columns`,
    for the groups in `by=` and for the blocks in `within=`. The name of the column stands first,
    then one of these:

    - A list gives the order: `{"AVISIT": ["Baseline", "Week 24"]}`.
    - A dictionary also gives new names. Your text stands first, the value in your data second:
      `{"ANRIND": {"Low": "LOW", "High": "HIGH"}}`.
    - A list as the value joins values:
      `{"ANRIND": {"High": "HIGH", "Not high": ["LOW", "NORMAL"]}}`. Do not join two visits: a
      person would have two values there, and the call stops.

    What you do not name is left out, and a note counts it. If you write nothing, the order comes
    from the data. [How it is found](../guide/order.md#put-the-values-in-your-order).

`at`
:   Shows only some of the times.

    - A list of numbers, `[0, 10, 20]`, or one number, `at=10`.
    - `"0 to 12 by 4"`: from the first number to the second, in steps of the third. Here 0, 4, 8 and
      12.
    - `"every 6"`: in equal steps up to the last time. It starts with 6 and not with 0.
    - A list of names, `["Baseline", "Week 24"]`, if the visits are names. Numbers then mean the
      column with the N at the end: `at=[1, 4]` takes the visits with 1 and 4 in `AVISITN`.

    If nobody has a value at one of your times, a note says so. The difference to `levels=`: `at=`
    only picks, and does not change the order or the names.

`across`
:   What stands side by side below each group. If you leave it out, everything stands below each
    other.

    - `"values"`: each of the `columns`, such as the value and its change. All of them must be
      numbers.
    - `"stats"`: each statistic, such as n, mean and SD. Choose them with [`.stats()`](stats.md).
    - `"levels"`: each value of a text column, such as low, normal and high. All `columns` must be
      text.

    The table gets wide: three groups with two values are six columns. With `"stats"` and `"levels"`
    there is no place for the line of `missing=`. A note below the table then says that these people
    are not counted.

`percent_of`
:   Who counts as 100%. It is only for text, because numbers have no percent.

    - `"known"`: everybody in the group with a value at that visit. This is the default.
    - `"group"`: everybody in the group, also those who have left the study. This is the N in the
      heading.
    - `"row"`: everybody in the line, so the groups of one line add up to 100%.

    An example: 86 people started, 57 have a value at week 24, and 56 of these are normal. That is
    98% with `"known"` and 65% with `"group"`. A note below the table says which one it is.

`pool`
:   One more column for groups that you join: `pool={"Any dose": ["Low Dose", "High Dose"]}`. Your
    text stands first, then the groups as the table shows them. The single groups stay. Use
    `levels=` if you want the joined column only.

`total`
:   One more column with everybody, at the right side.

    - `True`: the heading is "Total".
    - A text: your own heading, `total="All patients"`.
    - `False`: no such column.

`missing`
:   For text, each visit has a last line that counts the people of the group without a value at that
    visit. Most of them have left the study. The line has no percent, and it appears only if
    somebody is missing.

    - A text is the name of the line: `missing="No sample"`.
    - `False`: no line. A note below the table then says that these people are not counted.

    For numbers there is no such line. There `n` says how many people have a value.

`labels`
:   The names of your columns as the reader sees them: `labels={"AVAL": "Blood pressure (mmHg)"}`.
    One dictionary can serve all your tables, because each table takes only what it needs. A text in
    `columns` wins over it.

    You do not need it if your table has labels already, in `data.attrs["labels"]`. [Where they come
    from](../guide/names.md).

`confidence`
:   How sure the intervals are, as a number between 0 and 1. `0.90` gives a 90% interval. It has an
    effect only if the table shows an interval, for example with `.stats("mean (ci)")` or after
    [`.compare()`](compare.md).

## Examples

The data are from a public CDISC study: `adsl` has one row for each patient, `advs` (vital signs)
and `adlb` (laboratory) have one row for each patient, test and visit. `systolic` holds the systolic
blood pressure alone.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
adlb = pd.read_csv("data/adlb.csv")
systolic = advs[advs["PARAMCD"] == "SYSBP"]

safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
```

### A number at each visit

Name the column with the values and the column with the visits:

```python
safety.over_time(systolic, "AVAL", time="AVISIT")
```

With one statistic in a cell, each visit is one line:

```python
safety.over_time(systolic, "AVAL", time="AVISIT").stats("mean (sd)")
```

### `columns`: the value and the change

A dictionary gives your own text. The change must be a column of your data. The baseline has none,
so there is no line for it:

```python
safety.over_time(
    systolic, {"AVAL": "Value", "CHG": "Change from baseline"}, time="AVISIT"
).stats("mean (sd)")
```

### A column of text

Text gets a count and a percent of each value. `levels=` puts the values in order. The line
"Missing" counts the patients without a value:

```python
creatinine = adlb[adlb["PARAMCD"] == "CREAT"]
order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
safety.over_time(
    creatinine, {"ANRIND": "Creatinine"}, time="AVISIT", levels={"ANRIND": order}
)
```

`cumulative %` adds up the lines of one visit, from the top. The second line says how many patients
had a value that was not high:

```python
safety.over_time(
    creatinine, {"ANRIND": "Creatinine"}, time="AVISIT", levels={"ANRIND": order}
).stats(categories=["n (%)", "cumulative %"])
```

### `where=`: only some rows

`advs` holds three tests. Pick one, and only the visits after the baseline:

```python
safety.over_time(
    advs, "CHG", time="AVISIT", where={"PARAMCD": "PULSE", "AVISITN": ">1"}
).stats("mean (sd)")
```

### `time=`: names, numbers or two columns

The visits above are names. They follow the number column `AVISITN` of the data. A column of
numbers works too, here the day in a study of 50 chicks on four diets:

```python
chicks = pd.read_csv("data/chicks.csv")
first_days = chicks[chicks["day"] <= 6]
ts.over_time(
    first_days, {"weight": "Weight (g)"}, time="day", by="diet", id="chick"
).stats("mean (sd)")
```

Two columns are for time points inside a visit:

```python
pulse = pd.DataFrame(
    {
        "patient": [1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3],
        "visit": ["Day 1", "Day 1", "Day 8", "Day 8"] * 3,
        "when": ["Before the dose", "2 hours after"] * 6,
        "pulse": [68, 74, 70, 73, 81, 88, 79, 90, 62, 65, 64, 71],
    }
)
ts.over_time(
    pulse,
    {"pulse": "Pulse (beats/min)"},
    time=["visit", "when"],
    id="patient",
    levels={"when": ["Before the dose", "2 hours after"]},
).stats("mean (sd)")
```

### `levels=`: which visits, their order and their names

A list picks the visits and their order. A note counts the rows of the others:

```python
safety.over_time(
    systolic, "AVAL", time="AVISIT", levels={"AVISIT": ["Baseline", "Week 24"]}
).stats("mean (sd)")
```

A dictionary also gives new names. The new name stands first, the value of your data second:

```python
safety.over_time(
    creatinine,
    {"ANRIND": "Creatinine"},
    time="AVISIT",
    levels={
        "AVISIT": {"Start": "Baseline", "End of the study": "Week 24"},
        "ANRIND": order,
    },
    missing=False,
)
```

### `at=`: only some times

A list of numbers, or one number:

```python
ts.over_time(chicks, "weight", time="day", by="diet", id="chick", at=[0, 10, 20]).stats(
    "mean (sd)"
)
```

From one time to another, in equal steps:

```python
ts.over_time(
    chicks, "weight", time="day", by="diet", id="chick", at="0 to 12 by 4"
).stats("mean (sd)")
```

In equal steps up to the last time. This does not start at 0:

```python
ts.over_time(chicks, "weight", time="day", by="diet", id="chick", at="every 6").stats(
    "mean (sd)"
)
```

If the visits are names, write the names:

```python
safety.over_time(systolic, "AVAL", time="AVISIT", at=["Baseline", "Week 24"]).stats(
    "mean (sd)"
)
```

### `within=`: a block for each test

```python
safety.over_time(
    advs, "CHG", time="AVISIT", within="PARAM", at=["Week 8", "Week 24"]
).stats("mean (sd)")
```

The column can also be one of the subjects, such as the sex:

```python
safety.over_time(
    systolic,
    "AVAL",
    time="AVISIT",
    within="SEX",
    levels={"SEX": {"Women": "F", "Men": "M"}, "AVISIT": ["Baseline", "Week 24"]},
).stats("mean (sd)")
```

### `across=`: what stands beside each other

Without it only the groups stand beside each other. `"values"` puts the value and the change
under each group:

```python
safety.over_time(
    systolic, {"AVAL": "Value", "CHG": "Change"}, time="AVISIT", across="values"
).stats("mean (sd)")
```

`"stats"` puts the statistics there:

```python
safety.over_time(systolic, "AVAL", time="AVISIT", across="stats").stats(
    ["n", "mean", "sd"]
)
```

`"levels"` puts the values of a text column there. Here the response of the tumour in a made-up
cancer trial, month after month:

```python
tumours = pd.read_csv("data/cancer_adtr.csv")
patients = ts.subject_data(
    pd.read_csv("data/cancer_adsl.csv"),
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)
patients.over_time(
    tumours,
    {"AVALC": "Response"},
    time="MONTH",
    at=[2, 6, 12],
    levels={"AVALC": ["CR", "PR", "SD", "PD"]},
    across="levels",
)
```

### `percent_of=`: what 100% is

Without it, or with `"known"`, 100% is everybody with a value at that visit.
`"group"` takes everybody in the group, also those who left the study:

```python
safety.over_time(
    creatinine,
    {"ANRIND": "Creatinine"},
    time="AVISIT",
    at=["Week 24"],
    levels={"ANRIND": order},
    percent_of="group",
)
```

`"row"` takes everybody in the same line:

```python
safety.over_time(
    creatinine,
    {"ANRIND": "Creatinine"},
    time="AVISIT",
    at=["Week 24"],
    levels={"ANRIND": order},
    percent_of="row",
    missing=False,
)
```

### `missing=`: the line of those without a value

The line stands only below text. Give it your own name:

```python
safety.over_time(
    creatinine,
    {"ANRIND": "Creatinine"},
    time="AVISIT",
    at=["Week 24"],
    levels={"ANRIND": order},
    missing="No sample",
)
```

`missing=False` leaves it out:

```python
safety.over_time(
    creatinine,
    {"ANRIND": "Creatinine"},
    time="AVISIT",
    at=["Week 24"],
    levels={"ANRIND": order},
    missing=False,
)
```

### `by=`: other groups

The groups come from `safety`. For one table you can take another column of the subjects:

```python
safety.over_time(systolic, "AVAL", time="AVISIT", by="AGEGR1").stats("mean (sd)")
```

Two columns give two headings, one above the other:

```python
safety.over_time(
    systolic, "AVAL", time="AVISIT", by=["SEX", "AGEGR1"], at=["Baseline", "Week 24"]
).stats("mean (sd)")
```

### `pool=`: one more column for joined groups

```python
safety.over_time(
    systolic, "AVAL", time="AVISIT", pool={"Any dose": ["Low Dose", "High Dose"]}
).stats("mean (sd)")
```

### `total=`: a column with everybody

`True` calls it "Total". A text is its name:

```python
safety.over_time(systolic, "AVAL", time="AVISIT", total="All patients").stats(
    "mean (sd)"
)
```

### `labels=`: names for your columns

```python
safety.over_time(
    systolic,
    ["AVAL", "CHG"],
    time="AVISIT",
    at=["Week 8", "Week 24"],
    labels={"AVAL": "Systolic blood pressure (mmHg)", "CHG": "Change"},
).stats("mean (sd)")
```

### `id` and `out_of=`: without `ts.subject_data`

`id=` names the subject. `out_of=` is the table with all subjects, and the N of the headings comes
from it:

```python
ts.over_time(
    systolic,
    "AVAL",
    time="AVISIT",
    by="TRT01A",
    id="USUBJID",
    out_of=adsl,
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
).stats("mean (sd)")
```

### `confidence=`: 90% or 99% intervals

```python
safety.over_time(
    systolic, "CHG", time="AVISIT", where={"AVISITN": ">1"}, confidence=0.90
).stats("mean (ci)")
```

### Compare the groups at each visit

`.compare()` adds the difference from placebo with its interval, `.p_values()` a test at each visit.
The baseline has no change, so `where=` leaves it out:

```python
safety.over_time(systolic, "CHG", time="AVISIT", where={"AVISITN": ">1"}).stats(
    "mean (sd)"
).compare("Placebo").p_values()
```

`adjust=` allows for the value at baseline. [All parameters](compare.md)

```python
safety.over_time(systolic, "CHG", time="AVISIT", where={"AVISITN": ">1"}).stats(
    "mean (sd)"
).compare("Placebo", adjust=["BASE"])
```

### One model for all visits

`ts.mmrm` is a model for repeated values. It uses all visits of a patient together. Here the memory
score of the efficacy population, with the planned treatment:

```python
adqs = pd.read_csv("data/adqs.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
efficacy.over_time(
    adqs, {"CHG": "Change of ADAS-Cog (11)"}, time="AVISIT", where={"AVISITN": ">1"}
).stats("mean (sd)").compare("Placebo", adjust=["BASE*AVISIT"], method=ts.mmrm())
```

### The same as a figure

[All parameters](plot/means.md)

```python
safety.plot.means(systolic, "AVAL", time="AVISIT")
```

### When something is wrong

Two values of one patient at one visit stop, because nobody can say which one counts. The message
shows the column that tells them apart:

```{.python .error}
safety.over_time(advs, "AVAL", time="AVISIT")
```

Without the subject nobody can count the subjects:

```{.python .error}
ts.over_time(systolic, "AVAL", time="AVISIT")
```
