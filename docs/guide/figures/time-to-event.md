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
plot = (
    overall.compare("Chemotherapy")  # New drug against Chemotherapy
    .plot()
    .x_axis(label="Months", ticks="every 6")
    .y_axis(label="Alive (%)")
)
plot
```

The numbers below the curves are the patients at risk. The small marks on the curves are censored
patients, at the time they were last observed.

### Change the figure

Every part of the figure is a method with its name. This program puts the legend into the plot, draws the
chemotherapy group in gray, shades the confidence intervals and marks the first year:

```python
(
    plot.legend("upper right")
    .group("Chemotherapy", color="gray")
    .bands()
    .add_refline(x=12, label="Year 1")
)
```

| Change | Code |
|---|---|
| Set the [tick marks](../figures.md#tick-marks-on-an-axis) | `.x_axis(ticks="every 6")`, `"0 to 24 by 6"`, `[0, 3, 12, 24]` or `{"Start": 0, "1 year": 12}` |
| Show the confidence intervals | `.bands()`, or `.intervals(at=[6, 12, 24])` for bars at these times |
| Choose the statistics | `.stats("median", "hazard ratio")`. Also `"events"` and `"p"` |
| Print the percent alive after 1 and 2 years | `at=[12, 24]` where the table or the figure is made |
| Print the statistics in the plot | `.stats("hazard ratio", "p", loc="lower left")` |
| Show only the names of the groups | `.stats(visible=False)` |
| Remove the legend | `.legend(visible=False)` |
| Change the rows below the curves | `.axis_table("at risk", "events")`, or `.axis_table(visible=False)` for none |
| Change the marks of the censored patients | `.censored(marker="plus")`, or `.censored(visible=False)` for none |
| Remove the dotted lines at the median | `.medians(visible=False)` |
| Write another word | `.texts({"Censored": "Lost to follow-up"})` |

[All parts of the survival figure](../../reference/plot/survival.md#parts)

## Cumulative incidence with competing events

A patient who has discontinued for another reason can no longer discontinue because of an adverse event.
Kaplan-Meier estimates treat these patients as censored and overestimate the incidence. The cumulative
incidence function accounts for the competing event:

```python
trial = pd.read_csv("data/adsl.csv")
other = [
    reason for reason in trial["DCSREAS"].dropna().unique() if reason != "Adverse event"
]
stopped = ts.plot.cumulative_incidence(
    trial,
    id="USUBJID",
    by="TRT01A",
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    time="TRTDURD",
    event={"Discontinued due to an adverse event": {"DCSREAS": "Adverse event"}},
    competing={"discontinued for another reason": {"DCSREAS": other}},
    empty="no",
    at=84,
    time_unit="days",
).x_axis(label="Days", ticks="every 28", limits=(0, 196))
stopped
```

`event` is the event of interest, and `competing` the events that prevent it. The reason is empty for
patients who completed the study, and `empty="no"` says that this means no event. They are censored at their
last observation. `at=84` prints the incidence at day 84. Gray's test compares all groups.

To compare each dose with placebo, add `compare="Placebo"`: the figure then prints a hazard ratio and a
p-value for each dose. The parts are changed as in a survival figure:

```python
(
    stopped.stats("at 84", "p")
    .intervals(at=[56, 112, 168])
    .axis_table("at risk", "events")
)
```

[All parts of this figure](../../reference/plot/cumulative_incidence.md#parts)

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
).intervals()
```

`.intervals()` adds the confidence intervals. They are wide where few patients are left.

## Parameters

All parameters: [`ts.plot.survival`](../../reference/plot/survival.md), [`ts.plot.cumulative_incidence`](../../reference/plot/cumulative_incidence.md), [`ts.plot.hazard`](../../reference/plot/hazard.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
