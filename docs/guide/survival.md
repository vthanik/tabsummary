# Time to event

How long until it happened: the death, the relapse, the first adverse event? For some people it
has not happened when the study ends. You know only that it took longer. A plain mean would
be wrong, so this kind of data has its own methods.

| Word | What it means |
|---|---|
| Event | What you wait for, for example death |
| Censored | It had not happened when the person was last seen |
| Median survival | The time until half of the people had the event |
| Hazard ratio | How fast the event comes in one group, divided by the other. Below 1: it comes more slowly |

You need two columns: the time, and whether it happened.

```python
import pandas as pd
import tabular_summary as ts

lung = pd.read_csv("data/lung.csv")
lung["months"] = lung["days"] / 30.4375

table = ts.survival(
    lung,
    time={"months": "Survival (months)"},
    event={"died": 1},
    by="sex",
    at=[6, 12, 24],
)
table
```

`event={"died": 1}` says which value means "it happened". Every other value means "not yet". In
trial data it is often the other way round: `event={"CNSR": 0}`.

`at=` names the times at which the table shows how many are still without the event. You can
also write `at="0 to 24 by 6"`.

`NE` means "not estimable": the curve never came down that far.

## Compare the groups

```python
table.compare("Men").p_values()
```

A hazard ratio of 0.59 means that women died at about 0.59 times the speed of men. The
p-value is from the log-rank test.

The groups can differ in something that you want to allow for, such as the stage of the disease.
Name it in `strata=`:

```python
adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv").merge(adsl[["USUBJID", "STAGE"]])
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)

overall = patients.survival(
    adtte, time={"AVAL": "Survival (months)"}, event={"CNSR": 0}, where={"PARAMCD": "OS"}
)
# New drug against Chemotherapy
overall.compare("Chemotherapy", "hazard ratio (ci)", strata=["STAGE"]).p_values()
```

## Pick the rows

```python
overall.stats(["events (%)", "median (ci)", "follow-up"])
```

| Word | What it is |
|---|---|
| `events (%)`, `censored (%)` | People with and without the event |
| `median (ci)`, `q1, q3` | Time until half, a quarter, three quarters had it |
| `event-free (ci)` | Percent still without it, at each time of `at=` |
| `at risk` | People still watched, at each time of `at=` |
| `follow-up` | How long people were watched: the median, with the reversed method |
| `"mean time to 12 (ci)"` | The mean time without the event, counted up to month 12 |

## Draw the curve

```python
overall.compare("Chemotherapy").plot(
    x_axis={"ticks": "every 6", "label": "Months"}, y_axis={"label": "Alive"}
)
```

The curve comes from the same numbers as the table. [More about figures](figures.md).

## Look at groups of patients

```python
overall.compare("Chemotherapy", "hazard ratio (ci)").subgroups(["SEX", "STAGE", "ECOG"])
```

Each line is a small study of its own, so the intervals are wide. The question to ask is
whether the effect really differs between the lines: that is the p-value for interaction.

## The methods

The curve is by Kaplan and Meier, its limits are log-log, and the hazard ratio is from a Cox model
with the rule of Efron for equal times. The first two are the defaults of SAS. For equal
times SAS takes the rule of Breslow, so your hazard ratio can differ in the third digit. For the
other limits write `method="log"` or `method="plain"`.

## Parameters

All words are on [the reference page](../reference/survival.md).
