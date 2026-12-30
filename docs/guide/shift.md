# Shift tables and cross tables

A shift table compares the category at baseline with the category after baseline: how many subjects were
normal at baseline and high later? `crosstab` counts the combinations of two categorical columns.

The columns in this table are those of the example data: `AVISIT` is the visit, and `ANRIND` the
category at the visit.

| You need | Use |
|---|---|
| [One visit](#baseline-against-one-visit) | `where={"AVISIT": "Week 8"}` |
| [Each visit](#baseline-against-each-visit) | `within=["PARAM", "AVISIT"]` |
| [The worst value of all visits](#baseline-against-the-worst-value) | `highest="ANRIND"` |
| [The lowest and the highest value](#low-and-high-values) | Two tables in `ts.combine` |
| [Toxicity grades](#toxicity-grades) | Numbers in `levels` |
| [Only subjects who got worse](#only-subjects-who-got-worse) | `counts` |

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
later = adlb[adlb["AVISITN"] > 1]
```

`later` contains the visits after baseline. In these data, `BNRIND` is the category at baseline and
`ANRIND` the category at the visit. `PARAMCD` is the short name of the laboratory test and `PARAM` its
full name.

## Baseline against one visit

`within` names the column with the tests. Each test gets a block of its own:

```python
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Week 8"},
    within="PARAM",
    where={"AVISIT": "Week 8"},
    levels={"BNRIND": order, "ANRIND": order},
)
```

Each row shows the subjects in one baseline category, and the columns show their category at Week 8. For
some of the tests, or a single one, add them to `where`, for example `"PARAMCD": ["ALT", "BILI"]`.

## Baseline against each visit

With the tests and the visits in `within`, each test has a block for each visit:

```python
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "After baseline"},
    within=["PARAM", "AVISIT"],
    percent_of=["PARAM", "AVISIT"],
    where={"PARAMCD": ["ALT", "BILI"]},
    levels={"BNRIND": order, "ANRIND": order},
    labels={"PARAM": "test", "AVISIT": "visit"},
)
```

Fewer subjects attend the later visits. With the same columns in `percent_of`, the percentages are based on
the subjects with a result of the same test at the same visit, not on the whole group. The
note below the table says so, with the words from `labels`. Any other column works
in the same way, for example `within="SEX"`.

## Baseline against the worst value

Subjects have several visits after baseline. `highest` takes the highest category, so that each subject is
counted once:

```python
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Highest after baseline"},
    within="PARAM",
    highest="ANRIND",
    levels={"BNRIND": order, "ANRIND": order},
)
```

Unscheduled visits count too, as long as their rows are in the data. `total=True` adds a row and a column
with the totals.

## Low and high values

For calcium and potassium, a low and a high value are both abnormal, so there is no single worst value. Create one
table with `lowest` and one with `highest`, and combine them:

```python
def shift(**worst):
    return safety.crosstab(
        later,
        rows={"BNRIND": "Baseline"},
        columns={"ANRIND": "After baseline"},
        within="PARAM",
        where={"PARAMCD": ["CA", "K"]},
        levels={"BNRIND": order, "ANRIND": order},
        **worst,
    )


ts.combine({
    "Lowest value": shift(lowest="ANRIND"),
    "Highest value": shift(highest="ANRIND"),
})
```

A subject with a low value at one visit and a high value at another is counted in both parts. If your
data have one grade for low and one for high values, such as `ATOXGRL` and `ATOXGRH`, create one table for
each column.

## Toxicity grades

Grades are numbers. List them in `levels`, and an unobserved grade is shown with 0. Here
`BTOXGR` is the grade at baseline and `ATOXGR` the worst grade after baseline:

```python
adlbgr = pd.read_csv("data/adlbgr.csv")
grades = [0, 1, 2, 3]

safety.crosstab(
    adlbgr,
    rows={"BTOXGR": "Baseline grade"},
    columns={"ATOXGR": "Worst grade after baseline"},
    within="PARAM",
    where={"PARAMCD": ["ALT", "WBC", "SODIUM"]},
    levels={"BTOXGR": grades, "ATOXGR": grades},
    percent_of="BTOXGR",
    total={"first column": "N"},
    labels={"PARAM": "test"},
).precision(percent=".0f")
```

`total={"first column": "N"}` shows the number of subjects in each baseline grade first, which is also the
denominator of the row. Three groups with five columns each make a wide table. `.precision(percent=".0f")`
shows the percentages without decimals, which makes it narrower. The same table for several tests, with one page for each treatment: [Laboratory shift by
grade](../examples/lab-shift-grade.md).

## Only subjects who got worse

A shift table has many cells with 0. If only a worsening matters, count the subjects whose grade is
higher than at baseline:

```python
worse = adlbgr[adlbgr["ATOXGR"] > adlbgr["BTOXGR"]]
safety.counts(
    worse,
    {"PARAM": "Laboratory test", "ATOXGR": "Worst grade"},
    levels={"ATOXGR": {"Grade 1": 1, "Grade 2": 2, "Grade 3": 3}},
)
```

## Set the denominator

| Value | Denominator |
|---|---|
| default | All subjects in the group, including those without a value |
| `percent_of="known"` | All subjects of the group who are shown in the table |
| The column in `rows`, for example `percent_of="BNRIND"` | Subjects in the same row, here the same baseline category of the same test |
| A column in `within`, for example `percent_of="AVISIT"` | Subjects with a row in the same section |

```python
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Week 24"},
    within="PARAM",
    where={"AVISIT": "Week 24"},
    percent_of="BNRIND",
    levels={"BNRIND": order, "ANRIND": order},
    labels={"PARAM": "test"},
).precision(percent=".0f")
```

A subject without any row after baseline is not in the table. To count these subjects as `Missing`, add a
row for them to the data, with an empty category.

## Use it for an article

Any two categorical columns work, also without groups:

```python
births = pd.read_csv("data/births.csv")
ts.crosstab(
    births,
    rows={"race": "Race"},
    columns={"low_weight": "Low birth weight"},
    percent_of="race",
)
```

## Parameters

All parameters: [`ts.crosstab`](../reference/crosstab.md).
