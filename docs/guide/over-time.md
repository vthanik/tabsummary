# Values over time

Laboratory values, vital signs and scores are measured at several visits. This page makes tables with one
block for each visit. The data need one row for each subject, test and visit.

In the example data, `AVAL` is the value, `CHG` the change from baseline, `PARAM` the test and `AVISIT` the
visit. `AVISITN` is the number of the visit.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={
        "AVAL": "Value",
        "CHG": "Change from baseline",
        "PARAM": "Test",
        "AVISIT": "Visit",
        "TRT01A": "Treatment",
    },
)
```

Polars works the same: write `import polars as pl` and `pl.read_csv`. Where the programs differ, you
see two tabs.

## Summarize one test at each visit

Choose the test in `where`, and put the visit into `sections`. Then summarize the value:

```python
(
    safety.table(
        advs,
        where={"PARAMCD": "SYSBP"},
        sections="AVISIT",
        levels={"AVISIT": "AVISITN"},
    )
    .add_summary("AVAL")
)
```

`levels={"AVISIT": "AVISITN"}` sorts the visits by their number. `n` decreases from visit to visit because
subjects leave the study. N in the column label is the number of subjects in the treatment and does not change.

If you forget to choose a test, a subject has several rows at a visit, and the table stops:

```{.python .error}
safety.table(advs, sections="AVISIT").add_summary("AVAL")
```

## Summarize every test at each visit

Name two variables in `sections`, the test first. Each test gets a block, with its visits inside:

```python
(
    safety.table(
        advs, sections=["PARAM", "AVISIT"], levels={"AVISIT": "AVISITN"}
    )
    .add_summary("AVAL", stats="mean (sd)")
)
```

With the visit first, all tests of a visit stand together. `where` also chooses the visits:

```python
(
    safety.table(
        advs,
        where={"AVISIT": ["Baseline", "Week 24"]},
        sections=["AVISIT", "PARAM"],
    )
    .add_summary("AVAL", stats="mean (sd)")
)
```

Laboratory data work in the same way. The number of decimals follows the data of each test.
`"AVAL": "not missing"` leaves out the records of a visit without a value:

```python
adlb = pd.read_csv("data/adlb.csv")
(
    safety.table(
        adlb,
        where={"AVISIT": ["Baseline", "Week 24"], "AVAL": "not missing"},
        sections=["PARAM", "AVISIT"],
    )
    .add_summary("AVAL", stats="mean (sd)")
)
```

## Print each test on its own page

With many tests, put `PARAM` into `pages`. `{PARAM}` in the title is replaced by the test of the page:

```python
(
    safety.table(
        advs,
        pages="PARAM",
        sections="AVISIT",
        levels={"AVISIT": "AVISITN"},
    )
    .add_summary("AVAL", stats=["n", "mean (sd)"])
    .title("Vital signs by visit", "{PARAM}")
)
```

A file from `.save()` then has one page for each test, or [one file for each
test](files.md#one-file-for-each-page-value).

## Show the value and the change from baseline

Name both variables, one below the other:

```python
(
    safety.table(
        advs,
        where={"PARAMCD": "SYSBP"},
        sections="AVISIT",
        levels={"AVISIT": "AVISITN"},
    )
    .add_summary("AVAL", "CHG", stats=["n", "mean (sd)"])
)
```

The change from baseline must be a variable of your data. The package does not calculate it, because the
definition of baseline is part of the analysis plan.

To show the two side by side, add `ts.VARIABLES` to `columns`. The example
[Change beside the value](../examples/lab-change-beside.md) prints a whole laboratory table in this way:

```python
(
    safety.table(
        advs,
        where={"PARAMCD": ["SYSBP", "DIABP"]},
        columns=["TRT01A", ts.VARIABLES],
        sections=["PARAM", "AVISIT"],
        levels={"AVISIT": "AVISITN"},
        labels={"CHG": "Change"},
    )
    .add_summary("AVAL", "CHG", stats="mean (sd)")
)
```

| `columns` | Shown in columns |
|---|---|
| Left out | The treatments |
| `["TRT01A", ts.VARIABLES]` | The value and the change, within each treatment |
| `["TRT01A", ts.STATS]` | The statistics, within each treatment |
| `ts.STATS` | The statistics only |

## Show the statistics in columns

With `columns=ts.STATS`, the treatments stand in the rows. Name them in `sections`:

```python
(
    safety.table(
        advs,
        where={"PARAMCD": ["SYSBP", "DIABP"], "AVISIT": ["Baseline", "Week 24"]},
        columns=ts.STATS,
        sections=["PARAM", "TRT01A", "AVISIT"],
    )
    .add_summary("AVAL", stats=["n", "mean", "sd", "median", "min", "max"])
    .section_labels(own_column=True)
    .column_labels(row_labels="Visit")
)
```

`.section_labels(own_column=True)` gives each section a column of its own. To add a block for all treatments
together, give it a name in `levels`: [the complete example](../examples/vital-statistics.md).

## Compare with placebo at each visit

```python
visits = safety.table(
    advs,
    where={"PARAMCD": "SYSBP", "AVISITN": ">1", "CHG": "not missing"},
    sections="AVISIT",
    levels={"AVISIT": "AVISITN"},
).add_summary("CHG", stats="mean (sd)")

visits.add_comparison("difference (ci)", "p-value", to="Placebo")
```

Each visit has its own p-value. The change usually depends on the value at baseline. `covariates` adds it to
a linear model for each visit (ANCOVA):

```python
visits.add_comparison(
    "adjusted mean (se)",
    "difference (ci)",
    "p-value",
    to="Placebo",
    covariates=["BASE"],
)
```

Both tables use only the subjects with a value at the visit. A mixed model for repeated measures (MMRM)
analyzes all visits of a test together, so subjects who leave early still contribute the visits they had:
see [Models](models.md).

## Count categories at each visit

For a variable with text, use `add_count`. `percent_of=ts.NON_MISSING` takes the subjects with a result at
the visit as 100%. Here each subject has an ECG finding, and its change from baseline:

```python
adegint = pd.read_csv("data/adegint.csv")
(
    safety.table(
        adegint,
        where={"AVISIT": ["Baseline", "Week 24"]},
        sections="AVISIT",
        percent_of=ts.NON_MISSING,
        levels={
            "AVALC": [
                "Normal",
                "Abnormal, not clinically significant",
                "Abnormal, clinically significant",
            ],
            "CHGCAT": ["Worse", "No change", "Better"],
        },
        labels={"AVALC": "Finding", "CHGCAT": "Change of the finding"},
    ).add_count("AVALC", "CHGCAT")
)
```

[The complete example](../examples/ecg-findings.md) also has the worst finding on treatment.

## Use it for an article

Any repeated measurement works. This example has 50 chicks on four diets, weighed on 12 days. The data
have no separate file for the chicks, so start with `ts.table` and name the chick in `id`:

```python
chicks = pd.read_csv("data/chicks.csv")
(
    ts.table(
        chicks,
        id="chick",
        where={"day": [0, 6, 12, 18]},
        columns="diet",
        sections="day",
        labels={"weight": "Weight (g)", "diet": "Diet", "day": "Day"},
    )
    .add_summary("weight", stats=["n", "mean (sd)"])
)
```

## Several rows for one visit

If a subject has two rows for the same visit, the package does not choose one of them. It stops with a
message:

=== "pandas"

    ```python
    twice = pd.concat([chicks, chicks.query("chick == 1 and day == 6")])
    ```

=== "Polars"

    ```python
    twice = pl.concat([chicks, chicks.filter(chick=1, day=6)])
    ```

```{.python .error}
ts.table(twice, id="chick", columns="diet", sections="day").add_summary("weight")
```

- The rows are different tests: choose one in `where`, or name the variable in `sections` or `pages`.
- The rows are time points within the visit: name both variables, for example `sections=["AVISIT", "ATPT"]`.
- One of the rows is for the analysis: choose it with `where`, for example `where={"ANL01FL": "Y"}`.

## All arguments

- [`table`](../reference/table.md): `sections`, `pages` and `columns`
- [`add_summary`](../reference/table/add_summary.md): the statistics
- [`add_comparison`](../reference/table/add_comparison.md): differences and p-values
