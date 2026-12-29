{{signature}}

## See also

| | |
|---|---|
| [`plot.survival`](survival.md) | When no other event can come first |
| [Words of all figures](index.md#examples) | Colors, line types, axes, small figures, with a picture of each |
| [How long until it happened?](../../guide/figures/time-to-event.md) | The guide to it |

## Parameters

`data`
:   Your table, from pandas or Polars, with one row for each patient. After `ts.subject_data` you
    can leave it out if the times are in the table of the patients.

`time`
:   The column with the time until the first event, whichever it was: `time="days"`. For a patient
    without any event it is the time until the patient was last seen. A negative time stops with a
    message.

    - A name: `time="days"`. The label of the column stands under the axis.
    - A dictionary with your own text: `time={"days": "Days since the start"}`.

`event`
:   The event that the curve counts. The column stands first, then the value that means "it
    happened".

    - Short: `event={"outcome": "died"}`. The axis says "With the event (%)".
    - With your own text: `event={"Death": {"outcome": "died"}}`. The axis says "Death (%)".

    It is one event only. All others belong into `competing=`.

`competing`
:   The events that can come first, so that the event of `event=` cannot happen any more. It is
    written in the same way.

    - Short: `competing={"outcome": "transplant"}`.
    - With your own text: `competing={"Transplant": {"outcome": "transplant"}}`. The text stands in
      the note.
    - Several values: `{"DCSREAS": ["Death", "Lost to follow-up"]}`. They count as one competing
      event.

    You must write it. If no other event can come first, use [`ts.plot.survival`](survival.md) with
    `one_minus=True`. All patients who are in neither `event=` nor `competing=` count as last seen
    without an event.

`empty`
:   What an empty cell in the columns of `event=` and `competing=` means. Such a patient counts as
    last seen without an event, and a note says how many there are. `empty="no"` says that these
    cells are right, for example an empty reason for stopping. Then there is no note.

`at`
:   A time, for example `at=12`. The legend then shows how many percent had the event until this
    time, with the interval. Write it in the unit of the axis: in months if you wrote
    `show_in="months"`. If you leave it out, the legend has no such column.

`test`
:   Gray's test compares the curves of the groups, and its p value stands with the legend. A small p
    value says that the groups differ. `False` leaves it out. Without `by=` there is no test.

`bands`
:   `True` draws the interval around each curve as a light area. `False` is what you get. The thin
    curves of `competing_curves=` have no area.

`competing_curves`
:   `True` also draws how many patients had the competing event, as thin lines in the color of the
    group. Both curves of a group together never go above 100%. `False` is what you get.

`legend_numbers`
:   What stands beside the name of each group in the legend.

    - `True`: everything that is known.
    - A list, in your order: `legend_numbers=["at", "events"]`. The words are `"events"` (how many
      had the event), `"competing"` (how many had another event first) and `"at"` (the percent at
      the time of `at=`).
    - One word: `legend_numbers="events"`.
    - `False`: only the names.

    `"at"` needs `at=`.

`time_unit`
:   The unit of the time in your data: `"days"`, `"weeks"`, `"months"` or `"years"`. It gives the
    axis its name and marks at round places. If you leave it out, the name of the column stands
    under the axis.

`show_in`
:   Another unit for the axis, with the same words. `time_unit="days", show_in="months"` divides
    your days by 30.4375, the mean length of a month. It needs `time_unit=`.

`confidence`
:   How sure the intervals are, as a number between 0 and 1. `0.90` gives 90% intervals. You see
    them with `bands=True` and with `at=`.

## Examples

The patients of `liver` were followed for years: some died, and some got a new liver before. In the
study of `adsl` the patients took placebo, a low or a high dose for up to 6 months, and many stopped
early. `DCSREAS` is the reason and `TRTDURD` the number of days in treatment.

```python
import pandas as pd
import tabular_summary as ts

liver = pd.read_csv("data/liver.csv")
adsl = pd.read_csv("data/adsl.csv")
```

### `event=` and `competing=`: what you count, and what can come first

A patient with a new liver cannot die with the old one any more. So the transplant competes with the
death. All other patients were alive when last seen:

```python
ts.plot.cumulative_incidence(
    liver,
    time="days",
    event={"outcome": "died"},
    competing={"outcome": "transplant"},
)
```

With your own names, the figure and its notes say what they mean:

```python
death = {"Death": {"outcome": "died"}}
transplant = {"Transplant": {"outcome": "transplant"}}
ts.plot.cumulative_incidence(liver, time="days", event=death, competing=transplant)
```

A dictionary for `time=` puts your own text under the axis:

```python
ts.plot.cumulative_incidence(
    liver,
    time={"days": "Days since the patient joined the study"},
    event=death,
    competing=transplant,
)
```

### `time_unit=` and `show_in=`: days in the data, months on the axis

```python
ts.plot.cumulative_incidence(
    liver,
    time="days",
    event=death,
    competing=transplant,
    time_unit="days",
    show_in="months",
)
```

### `by=`: one curve for each group

Gray's test compares the groups. It is to these curves what the log-rank test is to survival curves:

```python
waiting = {
    "time": "days",
    "event": death,
    "competing": transplant,
    "time_unit": "days",
    "show_in": "months",
}
ts.plot.cumulative_incidence(liver, by="treatment", **waiting)
```

### In a trial: the patients once, then the figure

`ts.subject_data` knows the patients and their treatment. Several values can be one competing event:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
reasons = [*adsl["DCSREAS"].dropna().unique()]
other = [reason for reason in reasons if reason != "Adverse event"]
stop = {
    "time": "TRTDURD",
    "event": {"Stopped for an adverse event": {"DCSREAS": "Adverse event"}},
    "competing": {"Stopped for another reason": {"DCSREAS": other}},
    "time_unit": "days",
    "x_axis": {"ticks": "every 28", "max": 196},
}
safety.plot.cumulative_incidence(**stop)
```

### `at=`: the percent at one time, in the legend

```python
safety.plot.cumulative_incidence(at=84, **stop)
```

### `legend_numbers=`: what stands beside the names

The words are `"events"`, `"competing"` and `"at"`, in your order:

```python
safety.plot.cumulative_incidence(at=84, legend_numbers=["at", "events"], **stop)
```

One word is enough for one number:

```python
safety.plot.cumulative_incidence(legend_numbers="competing", **stop)
```

`False` leaves only the names:

```python
safety.plot.cumulative_incidence(legend_numbers=False, **stop)
```

### `test=`: without the p value

```python
safety.plot.cumulative_incidence(test=False, **stop)
```

### `bands=`: the interval around each curve

```python
ts.plot.cumulative_incidence(liver, by="treatment", bands=True, **waiting)
```

### `confidence=`: another width of the interval

It changes the bands and the interval in the legend:

```python
ts.plot.cumulative_incidence(liver, bands=True, at=60, confidence=0.90, **waiting)
```

### `competing_curves=`: the other event too

The thin lines show how many had the other event first:

```python
ts.plot.cumulative_incidence(liver, by="treatment", competing_curves=True, **waiting)
```

### `empty=`: an empty cell means that it did not happen

`DCSREAS` is empty for the patients who finished. The figures above say so in a note. `empty="no"`
says that these cells are right, and the note goes away:

```python
safety.plot.cumulative_incidence(empty="no", **stop)
```

### When something is wrong

Without a competing event the right figure is another one:

```{.python .error}
ts.plot.cumulative_incidence(liver, time="days", event={"outcome": "died"})
```

A percent at one time needs the time:

```{.python .error}
safety.plot.cumulative_incidence(legend_numbers=["events", "at"], **stop)
```
