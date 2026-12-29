# Values over time

Laboratory tests, blood pressure and scores are measured again and again. `over_time`
describes each visit. Your data have one row for each person and visit.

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

## Describe each visit

Name the column with the values, then the column with the visit:

```python
safety.over_time(advs, "AVAL", time="AVISIT", where={"PARAMCD": "SYSBP"})
```

`n` falls from visit to visit, because people leave the study. `N` in the heading stays:
it is everybody in the group.

## Show the value and the change

```python
safety.over_time(
    advs, ["AVAL", "CHG"], time="AVISIT", where={"PARAMCD": "SYSBP"}
).stats("mean (sd)")
```

The package does not calculate the change. It must be a column of your data, because only you
know which value is the start.

Beside each other, in place of below each other:

```python
safety.over_time(
    advs,
    ["AVAL", "CHG"],
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    across="values",
).stats("mean (sd)")
```

| `across=` | What stands beside each other |
|---|---|
| nothing | The groups only |
| `"values"` | The value and the change, under each group |
| `"stats"` | The statistics, under each group |
| `"levels"` | The answers of a text column, under each group |

## Make a block for each test

```python
safety.over_time(
    advs, "CHG", time="AVISIT", within="PARAM", levels={"AVISIT": ["Week 8", "Week 24"]}
).stats("mean (sd)")
```

`levels=` picks the visits and their order. If you leave it out, the visits follow the number
column `AVISITN`, if your data have one.

## Compare with placebo at each visit

```python
safety.over_time(
    advs, "CHG", time="AVISIT", where={"PARAMCD": "DIABP"},
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
).stats("mean (sd)").compare("Placebo").p_values()
```

A change depends on where somebody started. `adjust=` allows for that, with a model at each
visit (ANCOVA):

```python
safety.over_time(
    advs, "CHG", time="AVISIT", where={"PARAMCD": "DIABP"},
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
).stats("mean (sd)").compare("Placebo", adjust=["BASE"]).p_values()
```

One model over all visits together (MMRM) also uses what is known of people who left early:

```python
safety.over_time(
    advs, "CHG", time="AVISIT", where={"PARAMCD": "DIABP"},
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
).stats("mean (sd)").compare(
    "Placebo", adjust=["BASE*AVISIT"], method=ts.mmrm(covariance="unstructured")
).p_values()
```

`BASE*AVISIT` means that the effect of the start value may differ from visit to visit.

## Use text at each visit

A column of text gets a count and a percent for each value. 100% is everybody with a value at
that visit:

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

The same call with other names. 50 chicks on four diets, weighed on many days. `at=` picks
the days:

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

You can also write `at="0 to 18 by 6"` or `at="every 6"`.

## If somebody has two rows at one visit

Then nobody can say which one is right, and the package does not guess. It stops and shows
which column tells the rows apart:

```{.python .error}
twice = pd.concat([chicks, chicks.query("chick == 1 and day == 6")])
ts.over_time(twice, "weight", time="day", by="diet", id="chick")
```

Pick one row with `where=`, for example `where={"ANL01FL": "Y"}`, or show both with
`time=["AVISIT", "ATPT"]`.

## Parameters

All words are on [the reference page](../reference/over_time.md).
