{{signature}}

## See also

| | |
|---|---|
| [`over_time`](over_time.md) | Statistics at each visit |
| [`summary`](summary.md) | Descriptive statistics of the subjects |
| [`describe`](describe.md) | Every column of a data frame, or one column in full |
| [`Result.p_values`](p_values.md) | Add p-values |
| [`plot.shift`](plot/shift.md) | Laboratory values after baseline against baseline |
| [Shift tables and cross tables](../guide/shift.md) | User guide |

## Parameters

`data`
:   Data frame with both categories, usually with one row for each subject.

    If a subject has several rows, pass `id` and select the row that counts: with `where` for one
    visit, or with `highest` or `lowest` for the most extreme value. Without `id`, each row counts
    as a subject.

`rows`
:   Column whose values are the rows. In a laboratory shift table this is the value at baseline.

    - A column of `data`, for example `rows="BNRIND"`. The heading is the label of the column, or its
      name.
    - A dictionary with your own heading, for example `rows={"BNRIND": "Baseline"}`.
    - A column of the subjects, for example the treatment, `rows="TRT01A"`: each row prints its N, also
      counting subjects without a row in `data`. `by` must then not be set.

`columns`
:   Column whose values are the columns. In a laboratory shift table this is the value after
    baseline. Written as in `rows`, for example `columns={"ANRIND": "Week 8"}`. It must differ from
    `rows`.

`by`
:   Column that defines the groups, for example the treatment. Each group gets its own table, with N
    in the heading. `place` sets where they stand.

    - One column, for example `by="TRT01A"`.
    - Two columns, for example `by=["TRT01A", "SEX"]`. The headings of the first stand above those of
      the second.

    Default: one table with all subjects, or the groups of [`ts.subject_data`](subject_data.md).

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

`within`
:   Column that splits the table into blocks, one below the other. A list nests the blocks. A
    subject is counted once in each block.

    - A column of `data`, for example `within="PARAM"`: one block for each laboratory test.
    - A column of the subjects, for example `within="SEX"`: one block for women and one for men. The
      denominator is then the subjects of the block.
    - A dictionary, for example `within={"PARAM": "Laboratory test"}`: the same blocks, and the label
      is printed above the rows.

`where`
:   Selects rows of `data`. Default: all rows.

    - The column has one value, for example `{"AVISIT": "Week 8"}` for one visit.
    - The column has one of several values, for example `{"PARAMCD": ["ALT", "BILI"]}` for two
      laboratory tests.
    - A numeric comparison with `>`, `>=`, `<` or `<=`, for example `{"AVISITN": ">1, <4"}` for the
      numbers of the visits. A comma joins two of them.
    - The cell is empty, for example `{"ANRIND": None}`.
    - Any value except one, or an empty cell, for example `{"AVISIT": "!=Baseline"}`. `"!="` alone
      means that the cell is not empty.

    If you name several columns, all conditions must be true.
    [All conditions](../guide/order.md#select-rows-with-where). To select subjects, use
    the `where` of `ts.subject_data`.

`levels`
:   Order and names of the values of a column, for `rows`, `columns`, `by` and `within`.

    - A list sets the order, for example `{"ANRIND": ["LOW", "NORMAL", "HIGH"]}`.
    - A dictionary also renames, for example `{"ANRIND": {"Low": "LOW", "Normal": "NORMAL", "High":
      "HIGH"}}`. The new name comes first, then the value in the data.
    - A list on the right combines values, for example `{"ANRIND": {"Not high": ["LOW", "NORMAL"],
      "High": "HIGH"}}`.
    - A comparison makes categories of a number, for example `{"age": {"Below 20": "<20", "20 or older": ">=20"}}`.
      [Rules and an example](../guide/order.md#make-categories-of-a-number).

    A value that you list is always shown, with 0 if nobody has it. With `within`, a block shows only the
    values that occur in it. A value that you do not list is
    excluded, and a note counts it. By default, text is often sorted alphabetically, as HIGH, LOW,
    NORMAL, so set the order for a laboratory shift table.

`highest`
:   For subjects with several rows: uses the row with the highest value of this column.

    - The column in `columns`, for example `highest="ANRIND"`: the highest category. For text, set the
      order in `levels`, from the lowest to the highest.
    - Another column, for example `highest="AVAL"`, the measured value: the category at the visit with the
      highest result. This differs from the highest category if the normal range changes between visits.
      Results of different tests cannot be compared, so use one test, or `within="PARAM"`.

    With `within`, this applies to each block. Exclude the baseline visit with `where`, because it
    is a row of the subject too. Rows without a value in this column are ignored. A note states which value
    is used.

`lowest`
:   Same as `highest`, but with the lowest value, for tests where low values are critical, such as
    calcium. The order in `levels` still goes from the lowest to the highest. You can use only one
    of the two.

`total`
:   Adds a row and a column with the sums.

    - `True`: both are labeled `Total`.
    - `False`: no sums.
    - A string: your own label, for example `total="All mothers"`.
    - A dictionary: only the sums that you name, with their labels. `"first row"` and `"last row"` stand
      above and below the other rows, `"first column"` and `"last column"` at the left and at the right.

    The sums include only what the table shows, not the values excluded by `levels`. For a group
    with all subjects, use `total=True` in `ts.subject_data`, or `pool`.

`percent_of`
:   Denominator of the percentages.

    - `"group"`: all subjects of the group, also those without a value. This is the N in the
      heading.
    - `"known"`: all subjects shown in the table, so that the cells of a group add up to 100%.
    - `"row"`, or the name of the column in `rows`: the subjects of the same row. Of those who were
      normal at baseline, how many are high now?
    - The name of the column in `columns`, for example `"ANRIND"`: the subjects of the same column. Of
      those who are high now, how many were normal at baseline?
    - The name of a column in `within`, for example `"PARAM"`: the subjects with a row in the same
      block, here with this laboratory test.
    - A list of columns, for example `["PARAM", "AVISIT"]`: the subjects with the same value in all of
      them. If `within` has several columns, name all of them.

    A note names the denominator.

`missing`
:   Label of the row and the column for missing values. They appear only if values are missing.

    - `False`: neither row nor column. A footnote gives the number of subjects for whom at least
      one of the two values is missing, for example `Excluded: 36 subjects with missing values.` If
      `percent_of` is `"group"` or a column in `within`, they are still part of the denominator,
      and the footnote says `Not shown: 36 subjects with missing values, included in the denominator.`
    - A string: your own label, for example `missing="Not known"`.
    - A list of columns: only these have it, for example `missing=["BNRIND"]`.

    Subjects without any row in `data`, for example without this visit, count only in N.

`place`
:   Position of the groups in `by`.

    - `"beside"`: side by side, for two or three groups with few values.
    - `"below"`: one below the other, each with its name and N. The table then fits a portrait page.

`pool`
:   Adds a group that combines others: `pool={"Any dose": ["Low Dose", "High Dose"]}`. The key is
    the name of the new group. The original groups stay in the table. To replace them, use `levels`.

`labels`
:   Labels for your columns: `labels={"race": "Race of the mother"}`. One dictionary can serve all
    tables, because names that a table does not use are ignored. A label in `rows` or `columns`
    takes precedence.

    You do not need `labels` if the data frame has its labels in `data.attrs["labels"]`. [Where
    labels come from](../guide/names.md).

`confidence`
:   Confidence level of the intervals, between 0 and 1: `confidence=0.90` gives 90% intervals. It
    has an effect only if the cells show an interval, for example with `.stats(categories="%
    (ci)")`.

## Examples

`births` is a published study with 189 births, one row for each mother. The other data come from a public
CDISC study: `adsl` has one row for each subject, `adlb` one for each subject, laboratory test and visit,
and `adlbgr` one for each subject and test, with the toxicity grades. The ECG findings in `adegint` are
simulated.

```python
import pandas as pd
import tabsummary as ts

births = pd.read_csv("data/births.csv")
adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
adlbgr = pd.read_csv("data/adlbgr.csv")
adegint = pd.read_csv("data/adegint.csv")
```

### `rows=` and `columns=`: two categories

`rows` is the column whose categories become the rows, and `columns` the one whose categories
become the columns:

```python
ts.crosstab(births, rows="smokes", columns="low_weight")
```

A dictionary sets the labels:

```python
ts.crosstab(
    births,
    rows={"smokes": "Smoked during pregnancy"},
    columns={"low_weight": "Low birth weight"},
)
```

### A laboratory shift table

A shift table compares two time points. `BNRIND` contains the category at baseline (low, normal
or high), and `ANRIND` the category at the visit. `within` names the column with the tests, so each of the
five tests gets a block:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Week 8"},
    within="PARAM",
    where={"AVISIT": "Week 8"},
)
```

### A shift table without a baseline column

The ECG findings have the baseline in a row of its own. Put it beside the later rows first:

```python
baseline = adegint.loc[adegint["AVISIT"] == "Baseline", ["USUBJID", "AVALC"]]
ecg = adegint.merge(baseline.rename(columns={"AVALC": "BASEC"}), on="USUBJID")
findings = {
    "Normal": "Normal",
    "Abnormal": ["Abnormal, not clinically significant", "Abnormal, clinically significant"],
}
safety.crosstab(
    ecg,
    rows={"BASEC": "Baseline"},
    columns={"AVALC": "Week 24"},
    where={"AVISIT": "Week 24"},
    levels={"BASEC": findings, "AVALC": findings},
)
```

### `levels=`: order, names and combined values

The new name comes first, then the value in the data. A value that no subject has is shown too:

```python
order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Week 8"},
    within="PARAM",
    where={"AVISIT": "Week 8"},
    levels={"BNRIND": order, "ANRIND": order},
)
```

A list on the right combines values:

```python
high_or_not = {"Not high": ["LOW", "NORMAL"], "High": "HIGH"}
safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Week 16"},
    within="PARAM",
    where={"PARAMCD": ["ALT", "BILI", "CREAT"], "AVISIT": "Week 16"},
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
)
```

Toxicity grades are numbers. List them, and a grade that nobody has is shown too:

```python
grades = [0, 1, 2, 3]
safety.crosstab(
    adlbgr,
    rows={"BTOXGR": "Baseline grade"},
    columns={"ATOXGR": "Worst grade after baseline"},
    within="PARAM",
    where={"PARAMCD": ["WBC", "LYMPH", "PLAT"]},
    levels={"BTOXGR": grades, "ATOXGR": grades},
)
```

Comparisons make categories of a number, here the age and the weight of the mothers:

```python
ts.crosstab(
    births,
    rows={"age": "Age (years)"},
    columns={"mother_weight": "Weight (pounds)"},
    levels={
        "age": {"Below 20": "<20", "20 to 29": range(20, 30), "30 or older": ">=30"},
        "mother_weight": {"Below 110": "<110", "110 or more": ">=110"},
    },
    percent_of="row",
)
```

### `where=`: select rows

A single test at a single visit:

```python
safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Potassium, week 24"},
    where={"PARAMCD": "K", "AVISIT": "Week 24"},
    levels={"BNRIND": order, "ANRIND": order},
)
```

### `highest=` and `lowest=`: one of several values

A subject has several visits but is counted once. `highest` uses the highest value after
baseline:

```python
later = adlb[adlb["AVISITN"] > 1]
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Highest after baseline"},
    within="PARAM",
    where={"PARAMCD": ["ALT", "BILI", "CREAT"]},
    highest="ANRIND",
    levels={"BNRIND": order, "ANRIND": order},
)
```

For calcium and potassium, low values are a concern too, so `lowest` shows the other side:

```python
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Lowest after baseline"},
    within="PARAM",
    where={"PARAMCD": ["CA", "K"]},
    lowest="ANRIND",
    levels={"BNRIND": order, "ANRIND": order},
)
```

With the measured value, the table shows the category at the visit with the highest result:

```python
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "At the highest ALT"},
    where={"PARAMCD": "ALT"},
    highest="AVAL",
    levels={"BNRIND": order, "ANRIND": order},
)
```

### `within=`: one block for each test

```python
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Highest after baseline"},
    within="PARAM",
    highest="ANRIND",
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
)
```

With the test and the visit in `within`, each visit has its own block below its test. `percent_of` uses the
subjects with a result of this test at this visit:

```python
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Value at the visit"},
    within=["PARAM", "AVISIT"],
    where={"PARAMCD": ["ALT", "BILI"]},
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
    percent_of=["PARAM", "AVISIT"],
)
```

The column can also belong to the subjects, such as the sex:

```python
safety.crosstab(
    ecg,
    rows={"BASEC": "Baseline"},
    columns={"AVALC": "Week 24"},
    within="SEX",
    where={"AVISIT": "Week 24"},
    levels={
        "BASEC": findings,
        "AVALC": findings,
        "SEX": {"Women": "F", "Men": "M"},
    },
)
```

### `total=`: add totals

`True` adds a row and a column labeled `Total`:

```python
ts.crosstab(births, rows="race", columns="low_weight", total=True)
```

A string sets another label:

```python
ts.crosstab(births, rows="race", columns="low_weight", total="All mothers")
```

A dictionary sets the position and the label of each total. This table has a row at the top and a column at
the right:

```python
ts.crosstab(
    births,
    rows="race",
    columns="low_weight",
    total={"first row": "All mothers", "last column": "All births"},
)
```

One key alone gives one total. This table starts with the number of mothers in each row:

```python
ts.crosstab(
    births,
    rows="race",
    columns="low_weight",
    percent_of="row",
    total={"first column": "All mothers"},
)
```

### `percent_of=`: choose the denominator

By default, or with `"group"`, the denominator is the number of subjects in the group, including
those without a value:

```python
safety.crosstab(
    ecg,
    rows={"BASEC": "Baseline"},
    columns={"AVALC": "ECG finding, week 24"},
    where={"AVISIT": "Week 24"},
    levels={"BASEC": findings, "AVALC": findings},
    percent_of="group",
)
```

With `"known"`, it is the number of subjects in the table, here those with a finding at week 24:

```python
safety.crosstab(
    ecg,
    rows={"BASEC": "Baseline"},
    columns={"AVALC": "ECG finding, week 24"},
    where={"AVISIT": "Week 24"},
    levels={"BASEC": findings, "AVALC": findings},
    percent_of="known",
)
```

With `"row"`, it is the number of subjects in the row. This table shows how many of the mothers
who smoked had a child with a low birth weight:

```python
ts.crosstab(
    births, rows="smokes", columns="low_weight", percent_of="row", total=True
)
```

With the column of `columns`, it is the number of subjects below the same heading. This table
shows how many of the children with a low birth weight had a mother who smoked:

```python
ts.crosstab(
    births, rows="smokes", columns="low_weight", percent_of="low_weight", total=True
)
```

With a column of `within`, it is the number of subjects in the block:

```python
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Highest after baseline"},
    within="PARAM",
    highest="ANRIND",
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
    percent_of="PARAM",
)
```

### `missing=`: show missing values

Three subjects have no bilirubin result at week 24. They are counted in a separate column. Set
its label:

```python
safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Bilirubin, week 24"},
    where={"PARAMCD": "BILI", "AVISIT": "Week 24"},
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
    missing="Not known",
)
```

`missing=False` removes it, and a note says so:

```python
safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Bilirubin, week 24"},
    where={"PARAMCD": "BILI", "AVISIT": "Week 24"},
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
    missing=False,
)
```

### `place=`: the position of the groups

By default, the groups are placed side by side (`"beside"`). `"below"` gives a narrower table:

```python
safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Week 8"},
    within="PARAM",
    where={"PARAMCD": ["CA", "K"], "AVISIT": "Week 8"},
    levels={"BNRIND": order, "ANRIND": order},
    place="below",
)
```

### `by=`: the groups

```python
ts.crosstab(
    births,
    rows="race",
    columns="low_weight",
    by="smokes",
    levels={"smokes": {"Did not smoke": "no", "Smoked": "yes"}},
)
```

### `pool=`: add a combined group

```python
safety.crosstab(
    adlbgr,
    rows={"BTOXGR": "Baseline grade"},
    columns={"ATOXGR": "Worst grade after baseline"},
    within="PARAM",
    where={"PARAMCD": ["ALT", "AST", "GGT"]},
    levels={
        "BTOXGR": {"0": 0, "1 or higher": [1, 2, 3, 4]},
        "ATOXGR": {"0": 0, "1": 1, "2 or higher": [2, 3, 4]},
    },
    pool={"Any dose": ["Low Dose", "High Dose"]},
)
```

### `id` and `out_of=`: without `ts.subject_data`

`id` is the subject column. `out_of` is the data frame with all subjects, which gives the N in
the headings:

```python
ts.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Week 8"},
    within="PARAM",
    where={"AVISIT": "Week 8"},
    by="TRT01A",
    id="USUBJID",
    out_of=adsl,
    levels={
        "TRT01A": ["Placebo", "Low Dose", "High Dose"],
        "BNRIND": high_or_not,
        "ANRIND": high_or_not,
    },
)
```

### `labels=`: label the columns

```python
ts.crosstab(
    births,
    rows="race",
    columns="low_weight",
    labels={"race": "Race of the mother", "low_weight": "Low birth weight"},
)
```

### `.stats()` and `confidence=`: the statistics in the cells

Counts only:

```python
ts.crosstab(births, rows="race", columns="low_weight").stats("n")
```

Percentages with their 90% confidence intervals:

```python
ts.crosstab(
    births, rows="race", columns="low_weight", percent_of="row", confidence=0.90
).stats(categories="% (ci)")
```

These are the four numbers of each cell in PROC FREQ of SAS: the count, and the percent of the whole
table, of the row and of the column:

```python
ts.crosstab(births, rows="smokes", columns="low_weight", total=True).stats(
    ["n", "%", "row %", "column %"]
)
```

`row %` and `column %` do not depend on `percent_of`, which changes only `%`.

`cumulative n` and `cumulative %` add up the rows of each column from the top. The percent
reaches 100 only if the denominator is the column:

```python
ts.crosstab(
    births, rows="race", columns="smokes", percent_of="smokes"
).stats(["n (%)", "cumulative n (cumulative %)"])
```

### `.tables["cells"]`: the cells as a data frame

Use it to compare the table with your own numbers or for further calculations. It has one row for each
cell, and the numbers are not rounded:

```python
ts.crosstab(births, "smokes", "low_weight", percent_of="known").tables["cells"]
```

| Column | Meaning |
|---|---|
| `n` | Number of subjects |
| `expected` | Expected count if rows and columns are independent: row total times column total, divided by the total of the table |
| `percent` | Percentage shown in the table, with the denominator set in `percent_of` |
| `row_percent` | Percentage of the row total |
| `column_percent` | Percentage of the column total |

`expected` is available only here and is not printed in the table. The chi-square test compares it with
`n`.

`total=True` adds the totals as rows. In a row total, the category of the column is missing. In a column
total, the category of the row is missing. The last row is the grand total, where both are missing:

```python
ts.crosstab(
    births, "smokes", "low_weight", percent_of="known", total=True
).tables["cells"]
```

A total has no `expected`, `row_percent` and `column_percent`, as in the data set `CrossTabFreqs` of
PROC FREQ.

`pandas.crosstab` gives the same numbers in several calls. Missing values have their own row or
column, labeled `Missing`, and are part of the totals. `missing=False` excludes them, as PROC FREQ of SAS does.

### `.p_values()`: test the rows against the columns

Without `by`, the test asks whether the rows and the columns are related. The p-value stands below the
table. Default: the chi-square test.

```python
ts.crosstab(
    births,
    rows={"race": "Race"},
    columns={"low_weight": "Low birth weight"},
).p_values()
```

`"fisher"` is the exact test, for small counts:

```python
ts.crosstab(
    births,
    rows={"race": "Race"},
    columns={"low_weight": "Low birth weight"},
).p_values("fisher")
```

The test uses the cells that are counted. A total, and a row or column for missing values, are not part of it.
Without `id`, every row of the data counts as a subject. If a subject has several rows, the p-value would be too small, so
pass `id`.

The statistic and the degrees of freedom are in `.tables`:

```python
ts.crosstab(births, rows="race", columns="low_weight").p_values().tables["tests"]
```

### `.p_values()` with `by=`: test the groups

The test compares the values after baseline between the groups. With `strata`, subjects are
compared only with subjects of the same baseline category:

```python
safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Week 8"},
    within="PARAM",
    where={"AVISIT": "Week 8"},
    levels={"BNRIND": order, "ANRIND": order},
    place="below",
).p_values(strata=["BNRIND"])
```

### Errors

A subject with several visits would be counted in several cells. The message shows how to select
one visit:

```{.python .error}
safety.crosstab(later, rows="BNRIND", columns="ANRIND", within="PARAM")
```

In a shift table, both columns have the same categories. A test of independence does not say whether the
subjects changed, so the message names the tests that do:

```{.python .error}
ts.crosstab(
    adlbgr, rows="BTOXGR", columns="ATOXGR", where={"PARAMCD": "ALT"}
).p_values()
```

A value that `percent_of` does not accept:

```{.python .error}
ts.crosstab(births, rows="smokes", columns="low_weight", percent_of="column")
```
