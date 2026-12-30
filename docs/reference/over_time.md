{{signature}}

## See also

| | |
|---|---|
| [`summary`](summary.md) | Descriptive statistics of the subjects |
| [`crosstab`](crosstab.md) | Table of two categories, such as a laboratory shift |
| [`Result.compare`](compare.md), [`Result.p_values`](p_values.md) | Compare the groups at each visit |
| [`plot.means`](plot/means.md) | Mean of each group over time |
| [Values over time](../guide/over-time.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject and visit. If it contains several tests or scores,
    use `within` for one block each, for example `within="PARAM"`, or select one with `where`.

    After [`ts.subject_data`](subject_data.md) it does not need the treatment, which is found
    through the `id` column.

`columns`
:   Columns to describe at each visit.

    - One column, for example `"AVAL"`, the measured value.
    - A list of columns, for example `["AVAL", "CHG"]`, the value and its change from baseline. The
      label is the label of the column, or its name.
    - A dictionary with your own labels, for example `{"AVAL": "Value", "CHG": "Change"}`.

    A numeric column shows n, mean (SD), median, and min and max. Any other column shows the count
    and percent of each value. Change this with [`.stats()`](stats.md). A numeric column is treated
    as a category if you list its values in `levels`.

    A change from baseline is not calculated. It must be a column of the data. If the value comes
    first and its change second, both have the same number of decimals.

`time`
:   Column with the visits or times. Each value becomes a block of the table. A subject can have
    only one value at each time; two raise an error.

    - A column with names, for example `time="AVISIT"`. The order follows the numeric column with the
      same name and an `N` at the end, here `AVISITN`, if there is one. The order of `VISIT` follows
      `VISITNUM`. Otherwise the names are sorted, with Week 8 before Week 16.
    - A column with numbers, for example `time="day"`: the smallest comes first.
    - A list of two columns, for example `time=["AVISIT", "ATPT"]`: the visit and the time point within
      it, such as before and after the dose. With `time=["AVISIT", "PARAM"]`, all tests of a visit stand
      together.

`by`
:   Column that defines the groups, for example the treatment. Each of its values becomes a column
    of the table, with N in the heading.

    - One column, for example `by="TRT01A"`.
    - Two columns, for example `by=["TRT01A", "SEX"]`. The headings of the first stand above those of
      the second.

    N counts all subjects of the group, also those without a value at a visit. Default: one column
    with all subjects, or the groups of `ts.subject_data`. With `out_of` or `ts.subject_data`, it is a
    column of the subjects, and a treatment column with another name in `data` is not used.

`id`
:   Column that identifies the subject, for example `id="USUBJID"`. Required, because each subject has
    several rows. After `ts.subject_data` you need it only if this data frame uses another name for the
    column.

`out_of`
:   Data frame with all subjects, one row each. Use it if `data` does not contain every subject, or
    does not contain the groups. N and the groups are then taken from this data frame. Both data
    frames need the `id` column.

    For several tables of the same study, define the subjects once with
    [`ts.subject_data`](subject_data.md).

`within`
:   Column that splits the table into blocks, one below the other. A list nests the blocks, for
    example `["SEX", "PARAM"]`.

    - A column of `data`, for example `within="PARAM"`: one block for each laboratory test.
    - A column of the subjects, for example `within="SEX"`: one block for women and one for men. The
      denominator and the row `Missing` then refer to the subjects of the block, while N in the
      heading stays the whole group.
    - A dictionary, for example `within={"PARAM": "Laboratory test"}`: the same blocks, and the label
      is printed above the rows.

`where`
:   Selects rows of `data`. Default: all rows.

    - The column has one value, for example `{"PARAMCD": "SYSBP"}` for the systolic blood pressure.
    - The column has one of several values, for example `{"PARAMCD": ["SYSBP", "DIABP"]}`.
    - A numeric comparison with `>`, `>=`, `<` or `<=`, for example `{"AVAL": ">=100, <140"}`. A comma
      joins two of them.
    - The cell is empty, for example `{"CHG": None}`.
    - Any value except one, or an empty cell, for example `{"AVISIT": "!=Baseline"}`. `"!="` alone
      means that the cell is not empty.

    If you name several columns, all conditions must be true.
    [All conditions](../guide/order.md#select-rows-with-where), also for dates. To select
    subjects, use the `where` of `ts.subject_data`.

`levels`
:   Order and names of the values of a column. It applies to the visits in `time`, to categories in
    `columns`, to the groups in `by` and to the blocks in `within`.

    - A list sets the order, for example `{"AVISIT": ["Baseline", "Week 24"]}`.
    - A dictionary also renames, for example `{"ANRIND": {"Low": "LOW", "High": "HIGH"}}` for a
      laboratory result. The new name comes first, then the value in the data.
    - A list on the right combines values, for example `{"ANRIND": {"High": "HIGH", "Not high": ["LOW",
      "NORMAL"]}}`. Two visits cannot be combined, because a subject would have two values.
    - A comparison makes categories of a number, for example `{"CHG": {"0 or less": "<=0", "Above 0": ">0"}}`.
      [Rules and an example](../guide/order.md#make-categories-of-a-number).

    A value that you do not list is excluded, and a note counts it. By default, the order [comes
    from the data](../guide/order.md#set-the-order-of-the-values).

`at`
:   Times to show. Default: all times. Only rows with exactly this time count: nothing is rounded or
    estimated. [What each form shows](#at-select-times).

    - A list of numbers, for example `at=[0, 10, 20]`, or a single number, for example `at=10`. The numbers
      are in the unit of the column in `time`, such as days.
    - A sequence, for example `at="0 to 12 by 4"` for 0, 4, 8 and 12.
    - Equal steps up to the last time, for example `at="every 6"`, which starts with 6.
    - Names of visits, for example `at=["Baseline", "Week 24"]`, or a single name, for example
      `at="Week 24"`. If `levels` renames the visits, use the new names. An unknown name raises an error that
      lists the visits.

    For visits with names, [numbers refer to the column with the `N` at the end](#at-visits-with-names), such
    as `AVISITN`, and not to weeks. If `time` has two columns, `at` selects values of the first.

    A note names the times without any value. Unlike `levels`, `at` does not change the order or the
    names.

`across`
:   Places values, statistics or categories in columns of their own below each group. By default,
    everything is in rows.

    - `"values"`: one column for each of the `columns`, such as the value and its change. All must
      be numeric. To compare only one of them, name it in `of`, for example `.compare("Placebo",
      of="CHG")` for the change.
    - `"stats"`: one column for each statistic, such as n, mean and SD. Choose them with
      [`.stats()`](stats.md).
    - `"levels"`: one column for each category, such as low, normal and high. All `columns` must be
      categories.

    With `"stats"` and `"levels"` there is no room for the row of missing values. A note then says
    that these subjects are not counted.

`percent_of`
:   Denominator of the percentages of a category.

    - `"known"`: the subjects of the group with a value at this visit.
    - `"group"`: all subjects of the group, also those who left the study. This is the N in the
      heading.
    - `"row"`: all subjects of the row, so that the groups of a row add up to 100%.

    For example, 86 subjects started, 57 have a value at week 24, and 56 of these are normal. That
    is 98% with `"known"` and 65% with `"group"`. A note names the denominator.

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

`known`
:   Adds a row above the categories of each visit with the number of subjects who have a value.

    - `True`: the row is labeled `n`.
    - A string: your own label, for example `known="Assessed"`.
    - A list of columns: only these have the row, for example `known=["ANRIND"]`.

    Default: no such row. It is not available with `across`.

`missing`
:   Label of the row that counts, for a category, the subjects of the group without a value at the
    visit. Most of them have left the study. The row has no percent, and appears only if values are
    missing.

    - `False`: no such row. A note then says that these subjects are not counted.
    - A string: your own label, for example `missing="No sample"`.
    - A list of columns: only these have the row, for example `missing=["ANRIND"]`.

    Numeric columns do not have this row, because `n` gives the number of values.

`labels`
:   Labels for your columns: `labels={"AVAL": "Blood pressure (mmHg)"}`. One dictionary can serve
    all tables, because names that a table does not use are ignored. A label in `columns` takes
    precedence.

    You do not need `labels` if the data frame has its labels in `data.attrs["labels"]`. [Where
    labels come from](../guide/names.md).

`confidence`
:   Confidence level of the intervals, between 0 and 1: `confidence=0.90` gives 90% intervals. It
    has an effect only if the table shows an interval, for example with `.stats("mean (ci)")` or
    after [`.compare()`](compare.md).

## Examples

The data come from a public CDISC study, except the ECG data, which are simulated. Each data frame has one
row for each subject, test and visit:

| Data | Tests |
|---|---|
| `advs` | Vital signs: diastolic and systolic blood pressure, pulse rate |
| `adlb` | Laboratory: ALT, bilirubin, calcium, creatinine, potassium |
| `adeg` | ECG: only the QTcF interval |
| `adegint` | ECG: the finding as text, such as `Normal` |
| `adqs` | Questionnaire: only the cognitive score ADAS-Cog (11) |

The column `PARAM` holds the name of the test, `PARAMCD` its short name. `adsl` has one row for each
subject.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
adlb = pd.read_csv("data/adlb.csv")
adeg = pd.read_csv("data/adeg.csv")
adegint = pd.read_csv("data/adegint.csv")
adqs = pd.read_csv("data/adqs.csv")

safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AVAL": "Value", "CHG": "Change"},
)
```

### A numeric column at each visit, for every test

Name the column with the values, the column with the visits, and in `within` the column with the
tests:

```python
safety.over_time(advs, "AVAL", time="AVISIT", within="PARAM")
```

With a single statistic, each visit has one row. The number of decimals follows the data of each test:

```python
safety.over_time(adlb, "AVAL", time="AVISIT", within="PARAM").stats("mean (sd)")
```

If the data hold only one test, leave `within` out:

```python
safety.over_time(adeg, {"AVAL": "QTcF interval (ms)"}, time="AVISIT")
```

### `columns`: the value and the change

A dictionary sets the labels. The change must be a column of your data. It is empty at baseline,
so there is no row for it:

```python
safety.over_time(
    advs,
    {"AVAL": "Value", "CHG": "Change from baseline"},
    time="AVISIT",
    within="PARAM",
).stats("mean (sd)")
```

### A categorical column at each visit

For text, the table shows the number and percent of subjects in each category. `levels` sets the
order. The row `Missing` counts the subjects without a value:

```python
safety.over_time(
    adegint,
    {"AVALC": "ECG finding"},
    time="AVISIT",
    levels={
        "AVALC": [
            "Normal",
            "Abnormal, not clinically significant",
            "Abnormal, clinically significant",
        ]
    },
)
```

Laboratory results against the normal range, for every test:

```python
order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
safety.over_time(
    adlb,
    {"ANRIND": "Result"},
    time="AVISIT",
    within="PARAM",
    at="Week 24",
    levels={"ANRIND": order},
)
```

Comparisons in `levels` make categories of a number, here of the change in the cognitive score. A lower score
is better:

```python
safety.over_time(
    adqs,
    {"CHG": "Change of ADAS-Cog (11)"},
    time="AVISIT",
    where={"AVISITN": ">1"},
    levels={
        "CHG": {"Better by 4 or more": "<=-4", "Less than 4": ">-4, <4", "Worse by 4 or more": ">=4"}
    },
)
```

`cumulative %` adds up the rows of a visit from the top. The second row is the percent of
subjects whose value was not high:

```python
safety.over_time(
    adlb,
    {"ANRIND": "Result"},
    time="AVISIT",
    within="PARAM",
    where={"PARAMCD": ["ALT", "BILI"]},
    at="Week 24",
    levels={"ANRIND": order},
).stats(categories=["n (%)", "cumulative %"])
```

### `where=`: select rows

Select some of the tests, here two of five, and the visits after baseline:

```python
safety.over_time(
    adlb,
    "CHG",
    time="AVISIT",
    within="PARAM",
    where={"PARAMCD": ["ALT", "BILI"], "AVISITN": ">1"},
).stats("mean (sd)")
```

A single test needs no `within`. Put its name in the label:

```python
safety.over_time(
    advs,
    {"AVAL": "Pulse rate (beats/min)"},
    time="AVISIT",
    where={"PARAMCD": "PULSE"},
)
```

### `time=`: columns that define the time

The visits above are names. They are sorted by the numeric column `AVISITN` of the data. A
numeric column works too, here the day in a study of 50 chicks on four diets:

```python
chicks = pd.read_csv("data/chicks.csv")
first_days = chicks[chicks["day"] <= 6]
ts.over_time(
    first_days, {"weight": "Weight (g)"}, time="day", by="diet", id="chick"
).stats("mean (sd)")
```

With the visit and the test in `time`, all tests of a visit stand together. `within` would do the opposite,
all visits of a test together:

```python
safety.over_time(
    advs, "AVAL", time=["AVISIT", "PARAM"], at=["Baseline", "Week 24"]
).stats("mean (sd)")
```

Use two columns for time points within a visit:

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

### `levels=`: choose, order and rename the visits and the tests

A list selects the visits and sets their order. A note counts the rows of the other visits:

```python
safety.over_time(
    adqs,
    {"AVAL": "ADAS-Cog (11)"},
    time="AVISIT",
    levels={"AVISIT": ["Baseline", "Week 24"]},
).stats("mean (sd)")
```

A dictionary also renames. The new name comes first, then the value in the data. The same works for the
tests in `within`, here in the order systolic, diastolic, pulse:

```python
safety.over_time(
    advs,
    "AVAL",
    time="AVISIT",
    within="PARAMCD",
    levels={
        "PARAMCD": {
            "Systolic (mmHg)": "SYSBP",
            "Diastolic (mmHg)": "DIABP",
            "Pulse (beats/min)": "PULSE",
        },
        "AVISIT": {"Start": "Baseline", "End of the study": "Week 24"},
    },
).stats("mean (sd)")
```

### `at=`: select times

The chicks were weighed on the days 0, 2, 4 and so on up to 20, and on day 21:

| `at` | Days in the table | Remark |
|---|---|---|
| `[0, 10, 20]` | 0, 10, 20 | |
| `[20, 0]` | 0, 20 | The order of the data |
| `[3, 4]` | 4 | A note names 3, which has no values |
| `range(0, 9, 4)` | 0, 4, 8 | A `range` of Python ends before its last number |
| `"0 to 12 by 4"` | 0, 4, 8, 12 | The last number is included |
| `"0 to 12 by 5"` | 0, 10 | A note names 5. 12 is not a step |
| `"every 6"` | 6, 12, 18 | 0 is not included, and 21 is not a step |

If no time has a value, for example with `at=3`, the call raises an error. Several times in one text, such as
`"0, 10, 20"`, are not possible: write a list.

A list of numbers:

```python
ts.over_time(chicks, "weight", time="day", by="diet", id="chick", at=[0, 10, 20]).stats(
    "mean (sd)"
)
```

From one time to another in equal steps:

```python
ts.over_time(
    chicks, "weight", time="day", by="diet", id="chick", at="0 to 12 by 4"
).stats("mean (sd)")
```

In equal steps up to the last time:

```python
ts.over_time(chicks, "weight", time="day", by="diet", id="chick", at="every 6").stats(
    "mean (sd)"
)
```

### `at=`: visits with names

If the visits have names, use the names:

```python
safety.over_time(advs, "AVAL", time="AVISIT", within="PARAM", at=["Baseline", "Week 24"]).stats(
    "mean (sd)"
)
```

Numbers and steps count in the numeric column of the visits. In `advs`, `AVISITN` is 1, 2, 3 and 4 for
Baseline, Week 8, Week 16 and Week 24:

| `at` | Visits in the table |
|---|---|
| `[1, 4]` | Baseline, Week 24 |
| `"every 2"` | Week 8, Week 24 |
| `[8, 24]` | None: this raises an error. Write `["Week 8", "Week 24"]` |

```python
safety.over_time(advs, "CHG", time="AVISIT", within="PARAM", at="every 2").stats("mean (sd)")
```

### `within=`: one block for each test

```python
safety.over_time(
    advs, "CHG", time="AVISIT", within="PARAM", at=["Week 8", "Week 24"]
).stats("mean (sd)")
```

A dictionary prints a label above the rows:

```python
safety.over_time(
    adlb,
    "CHG",
    time="AVISIT",
    within={"PARAM": "Laboratory test"},
    at="Week 24",
).stats("mean (sd)")
```

The column can also belong to the subjects, such as the sex:

```python
safety.over_time(
    adeg,
    {"AVAL": "QTcF interval (ms)"},
    time="AVISIT",
    within="SEX",
    levels={"SEX": {"Women": "F", "Men": "M"}},
).stats("mean (sd)")
```

A list nests the blocks, here each test by age group:

```python
safety.over_time(
    advs,
    "AVAL",
    time="AVISIT",
    within=["PARAM", "AGEGR1"],
    at=["Baseline", "Week 24"],
).stats("mean (sd)")
```

### `across=`: place visits side by side

By default, only the groups are placed side by side. `"values"` places the value and its change
below each group:

```python
safety.over_time(
    adlb,
    {"AVAL": "Value", "CHG": "Change"},
    time="AVISIT",
    within="PARAM",
    across="values",
).stats("mean (sd)")
```

`"stats"` places the statistics there:

```python
safety.over_time(
    adqs, {"AVAL": "ADAS-Cog (11)"}, time="AVISIT", across="stats"
).stats(["n", "mean", "sd"])
```

`"levels"` places the values of a category there. This example shows the tumor response in a
simulated cancer trial, month by month:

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

### `percent_of=`: choose the denominator

By default, or with `"known"`, the denominator is the number of subjects with a value at this
visit. With `"group"`, it is the number of subjects in the group, including those who left the
study:

```python
findings = [
    "Normal",
    "Abnormal, not clinically significant",
    "Abnormal, clinically significant",
]
safety.over_time(
    adegint,
    {"AVALC": "ECG finding"},
    time="AVISIT",
    at="Week 24",
    levels={"AVALC": findings},
    percent_of="group",
)
```

With `"row"`, it is the number of subjects in the row:

```python
safety.over_time(
    adlb,
    {"ANRIND": "Result"},
    time="AVISIT",
    within="PARAM",
    at="Week 24",
    levels={"ANRIND": order},
    percent_of="row",
    missing=False,
)
```

### `known=`: show the number of subjects with a value

`known=True` adds the row `n` above the categories. A string is your own label:

```python
safety.over_time(
    adlb,
    {"ANRIND": "Result"},
    time="AVISIT",
    within="PARAM",
    where={"PARAMCD": ["K", "CREAT"]},
    at="Week 24",
    levels={"ANRIND": order},
    known="Tested",
    missing=False,
)
```

### `missing=`: show missing values

This row exists only for categories. Set its label:

```python
safety.over_time(
    adegint,
    {"AVALC": "ECG finding"},
    time="AVISIT",
    at="Week 24",
    levels={"AVALC": findings},
    missing="No ECG",
)
```

`missing=False` removes it:

```python
safety.over_time(
    adegint,
    {"CHGCAT": "Change from baseline"},
    time="AVISIT",
    at="Week 24",
    levels={"CHGCAT": ["Worse", "No change", "Better"]},
    missing=False,
)
```

### `by=`: choose other groups

The groups come from `safety`. A single table can use another column of the subjects, here
`AGEGR1`, the age group:

```python
safety.over_time(advs, "AVAL", time="AVISIT", within="PARAM", by="AGEGR1").stats(
    "mean (sd)"
)
```

Two columns give two levels of headings:

```python
safety.over_time(
    adeg, {"AVAL": "QTcF interval (ms)"}, time="AVISIT", by=["SEX", "AGEGR1"]
).stats("mean (sd)")
```

### `pool=`: add a combined group

```python
safety.over_time(
    adlb,
    "AVAL",
    time="AVISIT",
    within="PARAM",
    at=["Baseline", "Week 24"],
    pool={"Any dose": ["Low Dose", "High Dose"]},
).stats("mean (sd)")
```

### `total=`: add a total column

`True` uses the label `Total`. A string is your own label:

```python
safety.over_time(
    adqs, {"AVAL": "ADAS-Cog (11)"}, time="AVISIT", total="All patients"
).stats("mean (sd)")
```

### `labels=`: label the columns

```python
safety.over_time(
    advs,
    ["AVAL", "CHG"],
    time="AVISIT",
    within="PARAM",
    at=["Week 8", "Week 24"],
    labels={"AVAL": "Value at the visit", "CHG": "Change from baseline"},
).stats("mean (sd)")
```

### `id` and `out_of=`: without `ts.subject_data`

`id` is the subject column. `out_of` is the data frame with all subjects, which gives the N in
the headings:

```python
ts.over_time(
    advs,
    "AVAL",
    time="AVISIT",
    within="PARAM",
    by="TRT01A",
    id="USUBJID",
    out_of=adsl,
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
).stats("mean (sd)")
```

### `confidence=`: the confidence level

```python
safety.over_time(
    adeg,
    {"CHG": "Change in QTcF (ms)"},
    time="AVISIT",
    where={"AVISITN": ">1"},
    confidence=0.90,
).stats("mean (ci)")
```

### Compare the groups at each visit

`.compare()` adds the difference from placebo with its interval, and `.p_values()` a test at
each visit. The change is empty at baseline, so `where` excludes it:

```python
safety.over_time(advs, "CHG", time="AVISIT", within="PARAM", where={"AVISITN": ">1"}).stats(
    "mean (sd)"
).compare("Placebo").p_values()
```

`adjust` names the columns to adjust for, here `BASE`, the baseline value. See [all
parameters](compare.md).

```python
safety.over_time(advs, "CHG", time="AVISIT", within="PARAM", where={"AVISITN": ">1"}).stats(
    "mean (sd)"
).compare("Placebo", adjust=["BASE"])
```

### A mixed model for all visits

`ts.mmrm` is a mixed model for repeated measures. It uses all visits of a subject together. This
example analyzes the cognitive score of the efficacy population by planned treatment:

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

### Draw a figure

See [all parameters](plot/means.md).

```python
safety.plot.means(advs, "AVAL", time="AVISIT", panels="PARAM")
```

### Errors

Several values of the same subject at the same visit, because `within` is missing. The message
names the column in which they differ:

```{.python .error}
safety.over_time(advs, "AVAL", time="AVISIT")
```

Several rows for each subject, without `id`:

```{.python .error}
ts.over_time(advs, "AVAL", time="AVISIT", within="PARAM")
```
