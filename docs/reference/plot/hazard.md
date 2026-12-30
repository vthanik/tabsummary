{{signature}}

## See also

| | |
|---|---|
| [`plot.survival`](survival.md) | Percent of subjects without the event, as a curve |
| [`plot.cumulative_incidence`](cumulative_incidence.md) | Percent of subjects with the event, with a competing event |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Time to an event](../../guide/figures/time-to-event.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject.

`time`
:   Column with the time to the event, or to the last contact for subjects without the event, for
    example `time="AVAL"`. A subject without a time is excluded, and a note counts them.

`event`
:   Condition that defines the event, for example `event={"CNSR": 0}`, where `CNSR` is 0 for an event.
    All other subjects are censored.

`empty`
:   Meaning of an empty cell in the column of `event`. `"no"`: the event did not occur. Left out:
    unknown. The subject is excluded, and a note counts them.

`width`
:   Width of the intervals of time, in the unit of the axis: `width=3`. In a short interval, few
    events decide the hazard, so the line jumps. More than 200 intervals raise an error. Default: about
    10 intervals.

`stats`
:   What the figure shows in each interval.

    - `"hazard"`: the hazard. The default.
    - `"hazard (se)"`: also an error bar of one standard error.
    - `"hazard (ci)"`: also an error bar with the confidence interval, a normal approximation that is cut
      at 0.

    An interval without an event has a hazard of 0 and no error bar.

`time_unit`
:   Unit of the time in the data: `"days"`, `"weeks"`, `"months"` or `"years"`. It labels the axis
    and sets suitable ticks. Default: the axis shows the label of the column.

`show_in`
:   Unit to convert the times to, for example `time_unit="days", show_in="months"`. Requires
    `time_unit`. The hazard is then the number of events per subject and month.

`confidence`
:   Confidence level, between 0 and 1: `confidence=0.90` gives 90% intervals. It applies to
    `stats="hazard (ci)"`. Default: 0.95.

## Examples

`adsl` and `adtte` come from a simulated cancer trial with two treatments. The time in `AVAL` is in
months, and `CNSR` is 0 for a death. `lung` contains 228 subjects with advanced lung cancer.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
lung = pd.read_csv("data/lung.csv")
efficacy = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)
```

### `time=` and `event=`: when do the events occur?

The hazard in an interval is the number of events, divided by the time that the subjects spent in the
interval. A hazard of 0.05 per month means about 5 deaths for 100 subjects observed for a month:

```python
death = {"time": "AVAL", "event": {"CNSR": 0}, "where": {"PARAMCD": "OS"}}
efficacy.plot.hazard(adtte, **death, time_unit="months")
```

### `width=`: longer intervals

In the last intervals, few subjects are left and the line jumps. The numbers at risk below the axis show
this. Longer intervals give a calmer line:

```python
efficacy.plot.hazard(adtte, **death, time_unit="months", width=6)
```

### `stats=`: error bars

With the confidence interval:

```python
efficacy.plot.hazard(
    adtte, **death, time_unit="months", width=6, stats="hazard (ci)"
)
```

With one standard error, or with another confidence level:

```python
efficacy.plot.hazard(
    adtte, **death, time_unit="months", width=6, stats="hazard (se)"
)
```

```python
efficacy.plot.hazard(
    adtte, **death, time_unit="months", width=6, stats="hazard (ci)", confidence=0.90
)
```

### `show_in=`: convert days to months

```python
ts.plot.hazard(
    lung, time="days", event={"died": 1}, time_unit="days", show_in="months", width=3
)
```

### `empty=`: count empty cells as no event

`DCSREAS` is the reason why a subject stopped. It is empty for subjects who completed the trial:

```python
trial = pd.read_csv("data/adsl.csv")
ts.plot.hazard(
    trial,
    time="TRTDURD",
    event={"DCSREAS": "Adverse event"},
    empty="no",
    by="TRT01A",
    time_unit="days",
    width=28,
)
```

### The numbers behind the figure

```python
efficacy.plot.hazard(adtte, **death, time_unit="months", width=6).numbers
```

The time in an interval is estimated as in a life table: a subject with the event, or censored, in the
interval counts for half of it. In the first 6 months of chemotherapy, 80 subjects start, 5 die and nobody
is censored. The time is 6 × (80 - 5 / 2) = 465 months, and the hazard 5 / 465 = 0.011 per month.

### Errors

An interval needs a width above 0:

```{.python .error}
efficacy.plot.hazard(adtte, **death, width=0)
```
