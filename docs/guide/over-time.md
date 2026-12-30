# Values over time

Laboratory values, vital signs and scores are measured repeatedly. `over_time` summarizes them at each
visit. The data need one row per subject and visit.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"},
    labels={"AVAL": "Value", "CHG": "Change"},
)
```

## Summarize each visit

Name the column with the values, here `AVAL`, then the column with the visits, here `AVISIT`. `where`
selects one test, here the systolic blood pressure:

```python
safety.over_time(advs, "AVAL", time="AVISIT", where={"PARAMCD": "SYSBP"})
```

`n` decreases from visit to visit because subjects discontinue. `N` in the heading is the number of
subjects in the group and does not change.

## Show the value and the change from baseline

```python
safety.over_time(
    advs, ["AVAL", "CHG"], time="AVISIT", where={"PARAMCD": "SYSBP"}
).stats("mean (sd)")
```

The change from baseline must be a column of your data, here `CHG`. The package does not calculate it,
because the definition of baseline is part of the analysis plan.

To show both side by side:

```python
safety.over_time(
    advs,
    ["AVAL", "CHG"],
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    across="values",
).stats("mean (sd)")
```

| `across` | Shown in columns |
|---|---|
| default | The groups only |
| `"values"` | The value and the change, within each group |
| `"stats"` | The statistics, within each group |
| `"levels"` | The categories of a text column, within each group |

## Add a section for each test

```python
safety.over_time(
    advs, "CHG", time="AVISIT", within="PARAM", levels={"AVISIT": ["Week 8", "Week 24"]}
).stats("mean (sd)")
```

`levels` selects the visits and their order. Without it, the visits follow the matching numeric
column if your data have one: `AVISITN` for `AVISIT`, or `VISITNUM` for `VISIT`. For a single visit, use
`at`, for example `at="Week 24"`.

## Show the statistics in columns

`across="stats"` gives each statistic a column of its own. To print the treatments below each other,
leave `by` out of `ts.subject_data` and name the treatment in `within`:

```python
everybody = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})
everybody.over_time(
    advs,
    "AVAL",
    time="AVISIT",
    within=["PARAM", "TRT01A"],
    where={"PARAMCD": "SYSBP"},
    levels={
        "AVISIT": ["Baseline", "Week 24"],
        "TRT01A": {"Placebo": "Placebo", "High Dose": "High Dose", "Both": ["Placebo", "High Dose"]},
    },
    across="stats",
).stats(["n", "mean", "sd", "median", "min", "max"]).headings(
    "column", names=["Test", "Treatment", "Visit"]
)
```

An entry of `levels` with several values, here `"Both"`, adds a block for all of them together.
[A complete example](../examples/vital-statistics.md) has its files.

## Compare with placebo at each visit

```python
safety.over_time(
    advs, "CHG", time="AVISIT", where={"PARAMCD": "DIABP"},
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
).stats("mean (sd)").compare("Placebo").p_values()
```

The change usually depends on the baseline value. `adjust` adds the baseline value to a model at each
visit (ANCOVA):

```python
safety.over_time(
    advs, "CHG", time="AVISIT", where={"PARAMCD": "DIABP"},
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
).stats("mean (sd)").compare("Placebo", adjust=["BASE"]).p_values()
```

A mixed model for repeated measures (MMRM) analyzes all visits together, so subjects who discontinue
early still contribute their observed visits:

```python
safety.over_time(
    advs, "CHG", time="AVISIT", where={"PARAMCD": "DIABP"},
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
).stats("mean (sd)").compare(
    "Placebo", adjust=["BASE*AVISIT"], method=ts.mmrm(covariance="unstructured")
).p_values()
```

The term `BASE*AVISIT`, the baseline value by visit, allows the effect of the baseline value to differ
between visits.

## Summarize categories at each visit

A text column gets a count and a percentage for each category. The denominator is the number of subjects
with a value at that visit:

```python
adlb = pd.read_csv("data/adlb.csv")
safety.over_time(
    adlb,
    {"ANRIND": "Creatinine"},
    time="AVISIT",
    where={"PARAMCD": "CREAT"},
    levels={"ANRIND": {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}},
    missing=False,
)
```

`known=True` adds the row `n`, the number of subjects with a value at the visit. Two text columns, such as
a finding and its change from baseline, stand one below the other:

```python
adegint = pd.read_csv("data/adegint.csv")
safety.over_time(
    adegint,
    {"AVALC": "ECG finding", "CHGCAT": "Change from baseline"},
    time="AVISIT",
    levels={
        "AVISIT": ["Baseline", "Week 24"],
        "AVALC": [
            "Normal",
            "Abnormal, not clinically significant",
            "Abnormal, clinically significant",
        ],
        "CHGCAT": ["Worse", "No change", "Better"],
    },
    known=True,
    missing=False,
)
```

[The complete example](../examples/ecg-findings.md) also has the worst finding on treatment.

## Use it for an article

The same function works for any repeated measurement. This example has 50 chicks on four diets, weighed
on 12 days. `at` selects the days to show:

```python
chicks = pd.read_csv("data/chicks.csv")
ts.over_time(
    chicks,
    {"weight": "Weight (g)"},
    time="day",
    by="diet",
    id="chick",
    at=[0, 6, 12, 18],
).stats("mean (sd)")
```

A range also works: `at="0 to 18 by 6"` or `at="every 6"`.

## Several rows for one visit

If a subject has two rows for the same visit, the package does not choose one of them. It raises an error
and names the column that distinguishes the rows:

```{.python .error}
twice = pd.concat([chicks, chicks.query("chick == 1 and day == 6")])
ts.over_time(twice, "weight", time="day", by="diet", id="chick")
```

Select one row with `where`, for example `where={"ANL01FL": "Y"}`, or show both with
a list of two columns, the visit and the time point within it, for example `time=["AVISIT", "ATPT"]`.

## Parameters

All parameters: [`ts.over_time`](../reference/over_time.md).
