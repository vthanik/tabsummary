# Time to event

Time-to-event data record how long it takes until an event occurs, such as death, relapse or the first adverse event.
Some subjects have not had the event when the study ends. Their time is censored: the event had not occurred when they
were last observed. A mean of the observed times would be too short, so these data need their own methods.

| Term | Meaning |
|---|---|
| Event | The outcome of interest, for example death |
| Censored | The event had not occurred when the subject was last observed |
| Median survival | The time by which half of the subjects have had the event |
| Hazard ratio | The rate of the event in one group divided by the rate in the other. Below 1, the event occurs at a lower rate |

`.add_survival()` adds these results to a table. It needs three things:

1. `time`: the variable with the time to the event, or to the last observation.
2. `time_unit`: the unit of this time, `"days"`, `"weeks"`, `"months"` or `"years"`. Any other text, such as `"hours"`,
   prints as it stands.
3. `event`: a variable and the value that means "the event occurred".

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
patients = ts.table(lung, id="patient", columns="sex", labels={"days": "Survival"})
patients.add_survival(time="days", time_unit="days", event={"died": 1})
```

All values except the one in `event` are censored. Clinical trial data often use a censoring flag, in which 0 means that
the event occurred. Then write `event={"CNSR": 0}`.

`NE` means "not estimable": the curve does not reach the level needed for this number.

## Show another unit

`display_unit` changes the unit that prints. The data stay in days. A month has 30.4375 days, and a note says so:

```python
table = patients.add_survival(
    time="days", time_unit="days", display_unit="months", event={"died": 1}
)
table
```

## Show the percentage without the event

`times` adds the percentage without the event at the times that you name, here at 6, 12 and 24 months. The times are in the
unit that prints:

```python
table = patients.add_survival(
    time="days", time_unit="days", display_unit="months", event={"died": 1}, times=[6, 12, 24]
)
table
```

`times` also takes one time, `times=12`, or a text such as `times="every 6"` or `times="0 to 24 by 6"`.

After the last observed time of a group, the percentage is not known. The table then shows `NE`.

## Compare the groups

Name the group to compare with in `reference`:

```python
table.add_comparison("hazard ratio (ci)", "p-value", reference="Men")
```

A hazard ratio of 0.59 means that the rate of death in women was 0.59 times the rate in men. The p-value is from the
log-rank test. `tests` chooses another one: `"wilcoxon"`, `"tarone-ware"`, `"peto"` or `"wald"`.

Other results:

| Word | Result |
|---|---|
| `"difference at 12 (ci)"` | The difference of the percentages without the event at 12, in percentage points |
| `"median difference (ci)"`, `"q1 difference (ci)"`, `"q3 difference (ci)"` | The difference of the medians or quartiles |
| `"mean time difference to 12 (ci)"` | The difference of the mean event-free times up to 12 |
| `"mean time ratio to 12 (ci)"` | The ratio of these mean times |

To stratify the analysis by a baseline factor, such as the stage of the disease, name it in `strata`. The example is a
cancer trial. `where` chooses the endpoint, because the data have one row for each subject and endpoint:

```python
adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
trial = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"SEX": "Sex", "STAGE": "Stage", "ECOG": "ECOG score"},
)
overall = trial.table(
    adtte, where={"PARAMCD": "OS"}, labels={"AVAL": "Overall survival"}
).add_survival(time="AVAL", time_unit="months", event={"CNSR": 0})
overall.add_comparison("hazard ratio (ci)", "p-value", reference="Chemotherapy", strata=["STAGE"])
```

`covariates=["AGE"]` puts variables into the Cox model instead.
[More about both](compare.md#adjust-for-other-variables).

## Show several endpoints

If each subject has several endpoints and none is chosen, the table stops:

```{.python .error}
trial.table(adtte).add_survival(time="AVAL", time_unit="months", event={"CNSR": 0})
```

`row_groups` names the variable with the endpoints. Each endpoint has its own hazard ratio and p-value:

```python
(
    trial.table(adtte, row_groups="PARAM", labels={"PARAM": "Endpoint", "AVAL": "Time"})
    .add_survival(
        time="AVAL", time_unit="months", event={"CNSR": 0}, stats=["events (%)", "median (ci)"]
    )
    .add_comparison("hazard ratio (ci)", "p-value", reference="Chemotherapy", strata=["STAGE"])
)
```

## Choose the statistics

`stats` names the rows. For example, the events, the median and the median follow-up time:

```python
trial.table(adtte, where={"PARAMCD": "OS"}, labels={"AVAL": "Overall survival"}).add_survival(
    time="AVAL",
    time_unit="months",
    event={"CNSR": 0},
    stats=["events (%)", "median (ci)", "follow-up (ci)"],
)
```

| Statistic | Meaning |
|---|---|
| `"events (%)"`, `"censored (%)"` | Subjects with the event, and censored subjects |
| `"events/n"` | Subjects with the event, and all subjects |
| `"median (ci)"`, `"q1, q3"` | The median and quartiles of the time to the event |
| `"min, max"` | The shortest and the longest time. `+` marks a censored one |
| `"event-free (ci)"`, `"event-free (se)"` | Percentage without the event at each time in `times` |
| `"cumulative events"` | Subjects with the event up to each time in `times` |
| `"at risk"` | Subjects still under observation at each time in `times` |
| `"follow-up (ci)"` | Median follow-up time, by the reverse Kaplan-Meier method |
| `"mean time to 12 (ci)"` | Restricted mean event-free time up to month 12. Write your own time in place of 12 |

Without `stats`, the table shows the events, the censored subjects, the median and the quartiles, and
`"event-free (ci)"` if there are times in `times`. Write `"median (90% ci)"` for another level.

## Show the results at fixed times

Tumor assessments often take place every few months, and the report shows the percentage of subjects without progression
at some of these times. In the list of `stats`, `"ci"` after a statistic puts its interval into a row of its own.
`"difference at 12 (ci)"` compares the treatments at 12 months:

```python
progression = trial.table(
    adtte, where={"PARAMCD": "PFS"}, labels={"AVAL": "Progression-free survival"}
)
progression.add_survival(
    time="AVAL",
    time_unit="months",
    event={"CNSR": 0},
    times=[6, 9, 12],
    stats=["events (%)", "censored (%)", "median", "ci", "event-free", "ci"],
).add_comparison("difference at 12 (ci)", reference="Chemotherapy")
```

After 12 months, 26.8 percentage points more subjects were without progression in the new drug group.

With `stats_in_columns=True`, the times are the rows and the statistics stand side by side:

```python
trial.table(
    adtte, where={"PARAMCD": "PFS"}, columns="TRT01P", stats_in_columns=True
).add_survival(
    time="AVAL",
    time_unit="months",
    event={"CNSR": 0},
    times=[6, 9, 12],
    stats=["at risk", "event-free (ci)"],
)
```

For a page for each stage, see [Subgroups](subgroups.md#make-a-table-for-each-subgroup).

## Compare within subgroups

`subgroups` repeats the results in each subgroup. With `stats="events/n"`, each subgroup is one row:

```python
subgroups = (
    trial.table(
        adtte,
        where={"PARAMCD": "OS"},
        subgroups=["SEX", "STAGE", "ECOG"],
        labels={"AVAL": "Overall survival"},
    )
    .add_survival(time="AVAL", time_unit="months", event={"CNSR": 0}, stats="events/n")
    .add_comparison("hazard ratio (ci)", "interaction p-value", reference="Chemotherapy")
)
subgroups
```

Each subgroup has fewer subjects, so its interval is wider. The interaction p-value tests whether the treatment effect
differs between the subgroups.

## Plot the curves

`trial.plot.survival()` draws the Kaplan-Meier curves. It takes the same words for the time and the event:

```python
curves = (
    trial.plot.survival(adtte, time="AVAL", event={"CNSR": 0}, where={"PARAMCD": "OS"})
    .add_comparison("hazard ratio (ci)", "p-value", reference="Chemotherapy")
    .x_axis(label="Months", ticks="every 6")
    .y_axis(label="Alive (%)")
)
curves
```

To show how many have had the event, write `curve="events"`. The curve then rises from 0 %:

```python
trial.plot.survival(
    adtte, time="AVAL", event={"CNSR": 0}, where={"PARAMCD": "OS"}, curve="events"
).y_axis(label="Died (%)")
```

If another event can come first, such as a death before the relapse, this curve would be too high. Use
[`trial.plot.cumulative_incidence()`](../reference/plot/cumulative_incidence.md) there.

The hazard ratio in the figure has no strata. If the analysis plan asks for strata, take the hazard ratio from the table.
[More about figures](figures.md).

## Methods

The curves are Kaplan-Meier estimates with log-log confidence limits, as in SAS. The hazard ratio is from a Cox model
with the Efron method for tied event times. SAS uses the Breslow method by default, so its hazard ratio can differ
slightly. To use the Breslow method, add a [Cox model](models.md#time-to-event-cox-model) with
`options={"ties": "breslow"}`.

## Parameters

All parameters: [`add_survival`](../reference/table/add_survival.md).
