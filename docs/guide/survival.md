# Time to event

Time-to-event data record how long it takes until an event occurs, such as death, relapse or the first
adverse event. Some subjects have not had the event when the study ends. Their time is censored: the event
had not occurred when they were last observed. A mean of the observed times would be too short, so these
data need their own methods.

| Term | Meaning |
|---|---|
| Event | The outcome of interest, for example death |
| Censored | The event had not occurred when the subject was last observed |
| Median survival | The time by which half of the subjects have had the event |
| Hazard ratio | The rate of the event in one group divided by the rate in the other. Below 1, the event occurs at a lower rate |

The data need two columns: the time, and whether the event occurred.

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

`event={"died": 1}` names the value that means "the event occurred". All other values are censored.
Clinical trial data often use a censoring flag instead: `event={"CNSR": 0}`.

`at` sets the times for the event-free percentages. A range also works: `at="0 to 24 by 6"`.

`NE` means "not estimable": the curve does not reach the level needed for this number.

## Compare the groups

```python
table.compare("Men").p_values()
```

A hazard ratio of 0.59 means that the rate of death in women was 0.59 times the rate in men. The p-value
is from the log-rank test.

To stratify the analysis by a baseline factor, such as disease stage, name it in `strata`:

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

## Choose the statistics

```python
overall.stats(["events (%)", "median (ci)", "follow-up"])
```

| Statistic | Meaning |
|---|---|
| `events (%)`, `censored (%)` | Subjects with the event, and censored subjects |
| `median (ci)`, `q1, q3` | The median and quartiles of the time to the event |
| `event-free (ci)` | Percentage without the event at each time in `at` |
| `at risk` | Subjects still under observation at each time in `at` |
| `follow-up` | Median follow-up time, by the reverse Kaplan-Meier method |
| `"mean time to 12 (ci)"` | Restricted mean event-free time up to month 12 |

## Plot the curves

```python
overall.compare("Chemotherapy").plot(
    x_axis={"ticks": "every 6", "label": "Months"}, y_axis={"label": "Alive"}
)
```

The figure uses the same results as the table. [More about figures](figures.md).

## Compare within subgroups

```python
overall.compare("Chemotherapy", "hazard ratio (ci)").subgroups(["SEX", "STAGE", "ECOG"])
```

Each subgroup has fewer patients, so its interval is wider. The p-value for interaction tests whether the
treatment effect differs between the subgroups. Add it with `interaction=True`.

## Methods

The curves are Kaplan-Meier estimates with log-log confidence limits. The hazard ratio is from a Cox model
with the Efron method for tied event times. The first two are also the defaults of SAS. For ties, SAS uses
the Breslow method, so the hazard ratio can differ slightly. Other confidence limits are available with
`method="log"` or `method="plain"`.

## Parameters

All parameters: [`ts.survival`](../reference/survival.md).
