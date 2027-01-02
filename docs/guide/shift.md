# Shift tables and cross tables

A shift table compares the category at baseline with the category after baseline: how many subjects were
normal at baseline and high later? The baseline category stands in the rows, and the later one in the
columns. Each subject is counted in one cell.

| You need | Use |
|---|---|
| [One visit](#baseline-against-one-visit) | `where={"AVISIT": "Week 8"}` |
| [Each visit](#baseline-against-each-visit) | `sections=["PARAM", "AVISIT"]` |
| [The worst value of all visits](#baseline-against-the-worst-value) | `per_subject={"ANRIND": [...]}` |
| [The lowest and the highest value](#low-and-high-values) | Two steps, each with its own `per_subject` |
| [Toxicity grades](#toxicity-grades) | Numbers in `levels` |
| [Only subjects who got worse](#only-subjects-who-got-worse) | A variable with the worse grade |

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"PARAM": "Test", "AVISIT": "Visit", "BNRIND": "Baseline", "TRT01A": "Treatment"},
)
order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
```

Polars works the same: write `import polars as pl` and `pl.read_csv`. Where the programs differ, you
see two tabs.

The laboratory data have one row for each subject, test and visit:

| Variable | Meaning |
|---|---|
| `PARAM`, `PARAMCD` | The laboratory test, with its full name and its short name |
| `AVISIT`, `AVISITN` | The visit, as text and as a number. Baseline is 1 |
| `BNRIND` | The category at baseline: `LOW`, `NORMAL` or `HIGH` |
| `ANRIND` | The category at the visit |

`order` gives the categories their text and their order.

## Baseline against one visit

Put the category at the visit into `columns`, beside the treatment, and the tests into `sections`. Then count
the category at baseline:

```python
(
    safety.table(
        adlb,
        where={"AVISIT": "Week 8", "PARAMCD": ["ALT", "BILI"]},
        columns=["TRT01A", "ANRIND"],
        sections="PARAM",
        levels={"BNRIND": order, "ANRIND": order},
        labels={"ANRIND": "Week 8"},
    )
    .add_count("BNRIND")
)
```

100% is all subjects of the treatment, also those without a result at Week 8. So it is the N below the treatment, and the
table needs no column N. [With a column N](#toxicity-grades)

## One page for each treatment

Several treatments with three or more categories make a wide table. `pages` gives each treatment a page, and
the columns only hold the categories:

```python
(
    safety.table(
        adlb,
        where={"AVISIT": "Week 8", "PARAMCD": ["ALT", "BILI", "CREAT"]},
        columns="ANRIND",
        sections="PARAM",
        pages="TRT01A",
        levels={"BNRIND": order, "ANRIND": order},
        labels={"ANRIND": "Week 8"},
    )
    .add_count("BNRIND")
)
```

## Baseline against each visit

With the tests and the visits in `sections`, each test has a block for each visit:

```python
(
    safety.table(
        adlb,
        where={"AVISITN": ">1", "PARAMCD": "ALT"},
        columns=["TRT01A", "ANRIND"],
        sections=["PARAM", "AVISIT"],
        levels={"BNRIND": order, "ANRIND": order, "AVISIT": "AVISITN"},
        labels={"ANRIND": "After baseline"},
        percent_of="AVISIT",
    )
    .add_count("BNRIND")
)
```

Fewer subjects attend the later visits. `percent_of="AVISIT"` takes the subjects with a result of the test at
this visit as 100%. `levels={"AVISIT": "AVISITN"}` sorts the visits by their number.

## Baseline against the worst value

Subjects have several visits after baseline. `per_subject` takes one of them, here the highest category. The
categories are text, so list them from the lowest to the highest:

```python
(
    safety.table(
        adlb,
        where={"AVISITN": ">1", "PARAMCD": ["ALT", "BILI"], "ANRIND": "not missing"},
        columns=["TRT01A", "ANRIND"],
        sections="PARAM",
        per_subject={"ANRIND": ["LOW", "NORMAL", "HIGH"]},
        levels={"BNRIND": order, "ANRIND": order},
        labels={"ANRIND": "Highest value after baseline"},
    )
    .add_count("BNRIND")
)
```

`"ANRIND": "not missing"` leaves out the visits without a result. Otherwise a subject who has no result at any visit
stands in a column `Missing`. Unscheduled visits count too, as long as their rows are in the data. Without
`per_subject`, a subject could stand in two columns, and the table stops with a message.

## Low and high values

For calcium and potassium, a low and a high value are both abnormal, so there is no single worst value. Write one
step for the lowest value and one for the highest. `"lowest"` and `"highest"` need numbers, so give
the categories a number first:

=== "pandas"

    ```python
    adlb["RANGE"] = adlb["ANRIND"].map({"LOW": 1, "NORMAL": 2, "HIGH": 3})
    ```

=== "Polars"

    ```python
    numbers = {"LOW": 1, "NORMAL": 2, "HIGH": 3}
    adlb = adlb.with_columns(RANGE=pl.col("ANRIND").replace_strict(numbers, default=None))
    ```

```python
(
    safety.table(
        adlb,
        where={"AVISITN": ">1", "PARAMCD": ["CA", "K"]},
        columns=["TRT01A", "RANGE"],
        sections="PARAM",
        levels={"BNRIND": order, "RANGE": {"Low": 1, "Normal": 2, "High": 3}},
        labels={"RANGE": "value after baseline"},
    )
    .add_count("BNRIND", label="Lowest value, by baseline", per_subject={"RANGE": "lowest"})
    .add_count("BNRIND", label="Highest value, by baseline", per_subject={"RANGE": "highest"})
)
```

A subject with a low value at one visit and a high value at another is counted in both blocks. `label` also says that
the rows are the baseline, because it prints in place of the name of the variable. If your data have one grade for low
and one for high values, such as `ATOXGRL` and `ATOXGRH`, use these variables in two tables.

## Toxicity grades

Grades are numbers. List them in `levels`, and a grade that no subject has is shown with 0. Here `BTOXGR` is
the grade at baseline and `ATOXGR` the worst grade after baseline:

```python
adlbgr = pd.read_csv("data/adlbgr.csv")
grades = {"Grade 0": 0, "Grade 1": 1, "Grade 2": 2, "Grade 3": 3}
(
    safety.table(
        adlbgr,
        where={"PARAMCD": ["ALT", "WBC"]},
        columns="ATOXGR",
        sections="PARAM",
        pages="TRT01A",
        percent_of="BTOXGR",
        levels={"BTOXGR": grades, "ATOXGR": grades},
        labels={"BTOXGR": "Baseline grade", "ATOXGR": "Worst grade after baseline"},
    )
    .add_count("BTOXGR")
    .add_denominator()
    .precision(percent=".0f")
)
```

`percent_of="BTOXGR"` takes the subjects with the same grade at baseline as 100%, so each row adds up to 100%.
`.add_denominator()` prints this number in the column N. It needs `percent_of` with a variable, because the package
takes the number from there. A subject whose later value is empty counts in N and stands in a column `Missing`. A
subject without a record does not count. For another text above the column, write `.add_denominator(label="Patients")`.
`.precision(percent=".0f")` prints the percentages without decimals.

The table has two kinds of N. N beside the treatment counts all its subjects. The column N counts only the subjects of
this row: those with a result of this test and with this grade at baseline.

The same table with more tests and its files: [Laboratory shift by grade](../examples/lab-shift-grade.md).

## Only subjects who got worse

A shift table has many cells with 0. If only a worsening matters, make a variable that holds the grade if it is
higher than at baseline, and 0 if it is not. Then count it:

=== "pandas"

    ```python
    adlbgr["WORSE"] = adlbgr["ATOXGR"].where(adlbgr["ATOXGR"] > adlbgr["BTOXGR"], 0)
    ```

=== "Polars"

    ```python
    higher = pl.col("ATOXGR") > pl.col("BTOXGR")
    adlbgr = adlbgr.with_columns(WORSE=pl.when(higher).then("ATOXGR").otherwise(0))
    ```

```python
(
    safety.table(
        adlbgr,
        where={"PARAMCD": ["ALT", "WBC"]},
        sections="PARAM",
        percent_of=ts.WITH_RECORD,
        per_subject={"WORSE": "highest"},
        levels={"WORSE": {"Not worse": 0, "Grade 1": 1, "Grade 2": 2, "Grade 3": 3}},
        labels={"WORSE": "Worst grade"},
    )
    .add_count("WORSE")
)
```

## Set the denominator

| `percent_of` | 100% is |
|---|---|
| `ts.N` | All subjects of the treatment, including those without a value. The default |
| `ts.ROW`, or the variable in the rows, such as `"BNRIND"` | The subjects with the same category at baseline. `"BNRIND"` prints their number in a column N, `ts.ROW` in each cell |
| The variable beside the treatment, such as `"ANRIND"` | The subjects with the same category later |
| The innermost variable in `sections`, such as `"AVISIT"` | The subjects of the treatment with a row in this section |

`ts.WITH_RECORD` and `ts.NON_MISSING` look at one variable of the table. With the later category in the columns, that is
the same as `"ANRIND"`, so in a shift table write the name of the section.

A subject without any row after baseline is not in the cells of the table. To count these subjects as
`Missing`, add a row for them to the data, with an empty category:
[an example with missing values](../examples/lab-shift-missing.md).

## Use it for an article

Any two categorical variables work. Without two data sets, start with `ts.table` and name the variable with the
subjects in `id`. `percent_of=ts.ROW` makes each row add up to 100%:

```python
births = pd.read_csv("data/births.csv")
(
    ts.table(
        births,
        id="mother",
        columns="low_weight",
        percent_of=ts.ROW,
        labels={"race": "Race", "low_weight": "Low birth weight"},
    )
    .add_count("race")
)
```

## All arguments

- [`table`](../reference/table.md): `columns`, `sections`, `pages`, `percent_of` and `per_subject`
- [`add_count`](../reference/table/add_count.md): the rows
