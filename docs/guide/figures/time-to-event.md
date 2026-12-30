# Time to an event

These figures show the percentage of patients with or without an event over time. The data of the first
example are simulated. The second example uses the public CDISC pilot study.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"SEX": "Sex", "STAGE": "Stage", "ECOG": "ECOG score"},
)
```

## Survival curves

```python
adtte = pd.read_csv("data/cancer_adtte.csv")
overall = patients.survival(
    adtte, time={"AVAL": "Survival"}, event={"CNSR": 0}, where={"PARAMCD": "OS"}
)
overall.compare("Chemotherapy").plot(  # New drug against Chemotherapy
    x_axis={"ticks": "every 6", "label": "Months"}, y_axis={"label": "Alive"}
)
```

The numbers below the curves are the patients at risk. `bands=True` adds the confidence interval of each
curve as a band, and `bars_at=[6, 12, 24]` as vertical bars at these times.

### Change the appearance

`colors`, `line_types` and `symbols` set the style of each group. The symbols mark censored patients, at the
time they were last observed. `legend="top"` places the legend with its numbers above the curves:

```python
overall.compare("Chemotherapy").plot(
    x_axis={"ticks": "every 6", "label": "Months"},
    y_axis={"label": "Alive"},
    legend="top",
    colors={"Chemotherapy": "#666666", "New drug": "#c0392b"},
    line_types={"Chemotherapy": "dotted", "New drug": "solid"},
    symbols={"Chemotherapy": "circle", "New drug": "triangle"},
)
```

| Change | Code |
|---|---|
| Set the [tick marks](../figures.md#tick-marks-on-an-axis) | `x_axis={"ticks": "every 6"}`, `"0 to 24 by 6"`, `[0, 3, 12, 24]` or `{"Start": 0, "1 year": 12}` |
| Select the numbers in the legend | `legend_numbers=["median", "hazard ratio"]`. Also `"events"` and `"p"`, which needs `.p_values()` before `.plot()` |
| Show only the group names in the legend | `legend_numbers=False` |
| Remove the legend | `legend=False` |
| Use the same symbol for all groups | `symbols="plus"` |
| Move the key "Censored" | `censored="top right"`, `censored=(1, 0.85)` or `censored="legend"` |
| Change the label of the key | `texts={"Censored": "Lost to follow-up"}` |
| Remove the symbols and the dotted lines at the median | `censored=False`, `medians=False` |
| Remove the numbers below the curves | `numbers_below=False` |

## Cumulative incidence with competing events

A patient who has discontinued for another reason can no longer discontinue because of an adverse event.
Kaplan-Meier estimates treat these patients as censored and overestimate the incidence. The cumulative
incidence function accounts for the competing event:

```python
trial = pd.read_csv("data/adsl.csv")
other = [
    reason for reason in trial["DCSREAS"].dropna().unique() if reason != "Adverse event"
]
ts.plot.cumulative_incidence(
    trial,
    id="USUBJID",
    by="TRT01A",
    time="TRTDURD",
    event={"Discontinued due to an adverse event": {"DCSREAS": "Adverse event"}},
    competing={"Discontinued for another reason": {"DCSREAS": other}},
    time_unit="days",
    x_axis={"ticks": "every 28", "max": 196, "label": "Days"},
)
```

`event` is the event of interest, and `competing` the events that prevent it. All other patients are
censored at their last observation. `at=84` adds the incidence at day 84 to the legend.

## The hazard over time

A survival curve shows how many patients are still without the event. The hazard shows when the events
occur: it is the number of events per patient and month, in each interval of time. `width` sets the length
of the intervals:

```python
patients.plot.hazard(
    adtte,
    time="AVAL",
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
    time_unit="months",
    width=6,
    stats="hazard (ci)",
)
```

## Parameters

All parameters: [`ts.plot.survival`](../../reference/plot/survival.md), [`ts.plot.cumulative_incidence`](../../reference/plot/cumulative_incidence.md), [`ts.plot.hazard`](../../reference/plot/hazard.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
