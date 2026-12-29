# Values over time

Laboratory values, vital signs and scores are measured repeatedly. `over_time` summarizes them at each
visit. The data need one row per subject and visit.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"},
    labels={"AVAL": "Value", "CHG": "Change"},
)
```

## Summarize each visit

Name the column with the values, then the column with the visits:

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

The change from baseline must be a column of your data. The package does not calculate it, because the
definition of baseline is part of the analysis plan.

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

`levels` selects the visits and their order. Without it, the visits follow the numeric column `AVISITN`
or `VISITNUM` if your data have one. For a single visit, `at="Week 24"` is enough.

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

`BASE*AVISIT` allows the effect of the baseline value to differ between visits.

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
`time=["AVISIT", "ATPT"]`.

## Parameters

All parameters: [`ts.over_time`](../reference/over_time.md).
