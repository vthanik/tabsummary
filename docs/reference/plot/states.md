{{signature}}

## See also

| | |
|---|---|
| [`plot.swimmer`](swimmer.md) | The periods of each subject, one lane for each |
| [`plot.sankey`](sankey.md) | Changes between categories from one visit to the next |
| [`plot.cumulative_incidence`](cumulative_incidence.md) | One type of event with a competing event |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Values over time](../../guide/figures/over-time.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject and period: the state, its start and its end. A subject
    is in one state at a time, so the periods of a subject must not overlap.

`state`
:   Column with the state, for example `state="state"`. `levels` sets the order: the first state is at
    the bottom. A state that you leave out is not drawn, but its subjects still count in the 100%.

`start`
:   Column with the start of the period, a number or a date, for example `start="from"`.

`end`
:   Column with the end of the period, for example `end="to"`. The next period of the subject starts at
    the same time. After the last period, the subject is no longer followed and leaves the 100%. A
    period without a start or an end is not drawn, and a note counts it.

`time_unit`
:   Unit of the time in the data: `"days"`, `"weeks"`, `"months"` or `"years"`. It labels the axis and
    sets suitable ticks. With `"days"`, the period from day 5 to day 7 has three days, and the next one
    starts at day 8. [Where a day is drawn](timeline.md#time_unit-where-a-day-is-drawn).

`show_in`
:   Unit to convert the times to, for example `time_unit="days", show_in="months"`. Requires
    `time_unit`.

## Examples

`adsl` and `adtte` come from a simulated cancer trial. Each subject is on treatment for `TRTDURM`
months, then off treatment, until death or the last contact. The figure ends at month 24, and a subject
who died stays in it until then:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")

last = adtte[adtte["PARAMCD"] == "OS"].merge(adsl[["USUBJID", "TRTDURM"]])
last["AVAL"] = last["AVAL"].clip(upper=24)
stop = last["TRTDURM"].clip(upper=last["AVAL"])
dead = last[last["CNSR"] == 0]
periods = pd.concat(
    [
        last.assign(state="On treatment", start=0, end=stop),
        last.assign(state="Off treatment", start=stop, end=last["AVAL"]),
        dead.assign(state="Dead", start=dead["AVAL"], end=24),
    ]
)
periods = periods[periods["start"] < periods["end"]]
periods = periods[["USUBJID", "state", "start", "end"]]
periods.sort_values(["USUBJID", "start"]).head(4)
```

```python
efficacy = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)
order = {"state": ["Dead", "Off treatment", "On treatment"]}
```

### `state=`, `start=` and `end=`: one area for each state

The height of an area is the percent of the subjects who are in this state at this time. The numbers
below the axis are the subjects who are followed at this time, so they are the 100%. If many subjects
leave the study alive, the percent of deaths is too high. [`plot.survival`](survival.md) takes this into
account:

```python
efficacy.plot.states(
    periods, "state", start="start", end="end", levels=order, time_unit="months"
)
```

### `start=` and `end=`: a gap between two periods

In a gap, the subject is not part of the 100%. Here, subject 1 has no state from 4 to 5, so the number at
risk falls from 3 to 2 and rises again. If a state continues, let the next period start where the last one
ends:

```python
gap = pd.DataFrame({
    "id": [1, 1, 2, 3],
    "state": ["On", "Off", "On", "On"],
    "from": [0, 5, 0, 0],
    "to": [4, 10, 10, 10],
})
ts.plot.states(
    gap, "state", start="from", end="to", id="id", x_axis={"ticks": [0, 4, 4.5, 5, 10]}
)
```

### `show_in=`: another unit of time

```python
efficacy.plot.states(
    periods,
    state="state",
    start="start",
    end="end",
    levels=order,
    time_unit="months",
    show_in="years",
)
```

### `levels=`: leave out a state

The white area is the state that is left out. The other percents do not change:

```python
efficacy.plot.states(
    periods,
    "state",
    start="start",
    end="end",
    levels={"state": ["Dead", "Off treatment"]},
    time_unit="months",
)
```

### `colors=` and `numbers_below=`: change the appearance

```python
efficacy.plot.states(
    periods,
    "state",
    start="start",
    end="end",
    levels=order,
    time_unit="months",
    colors={"Dead": "#4d4d4d", "Off treatment": "#f4a582", "On treatment": "#92c5de"},
    numbers_below=False,
)
```

### Errors

The columns with the start and the end are required:

```{.python .error}
efficacy.plot.states(periods, "state", start="start")
```
