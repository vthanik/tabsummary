{{signature}}

## See also

| | |
|---|---|
| [`plot.survival`](survival.md) | Kaplan-Meier curves |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Time to an event](../../guide/figures/time-to-event.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject. After `ts.subject_data`, you can leave it out if the
    times are in the data frame of the subjects.

`time`
:   Column with the time to the first event of any type, or to the last contact for subjects without
    an event. A negative time raises an error.

    - The name of the column, for example `time="days"`. The axis shows the label of the column.
    - A dictionary with your own label, for example `time={"days": "Days since the start"}`.

`event`
:   Condition that defines the event of interest. All other events belong in `competing`.

    - A column and its value, for example `event={"outcome": "died"}`. The axis is labeled `With the
      event (%)`.
    - The same with your own name, for example `event={"Death": {"outcome": "died"}}`. The axis is
      labeled `Death (%)`.

`competing`
:   Condition that defines the competing events, after which the event of interest can no longer
    occur. Required. If there are none, use [`ts.plot.survival`](survival.md) with `one_minus=True`.
    Subjects with neither event are censored.

    - One value, for example `competing={"outcome": "transplant"}`.
    - The same with your own name for the note, for example `competing={"Transplant": {"outcome":
      "transplant"}}`.
    - Several values, combined into one competing event, for example `competing={"DCSREAS": ["Death",
      "Lost to follow-up"]}`.

`empty`
:   Meaning of an empty cell in the columns of `event` and `competing`. Such a subject is censored,
    and a note counts them. `"no"` confirms that no event occurred, for example for an empty reason
    for discontinuation, and removes the note.

`at`
:   Time at which the legend shows the cumulative incidence with its interval: `at=12`. It is in the
    unit of the axis, so in months with `show_in="months"`.

`test`
:   If `True`, shows the p-value of Gray's test for a difference between the groups. Requires `by`. Groups
    of `total` and `pool` have a curve, but are not in the test, because they share subjects with the
    other groups.

`bands`
:   If `True`, draws the confidence interval of each curve as a band, except for the curves of
    `competing_curves`.

`bars_at`
:   Times at which a vertical bar shows the confidence interval of each curve: `bars_at=[6, 12, 24]`, in
    the unit of the axis. The bars of the groups stand beside each other. A note names the times and the
    groups without an interval, for example because nobody had the event yet.

`competing_curves`
:   If `True`, also draws the cumulative incidence of the competing events, as thin lines in the
    color of the group.

`legend_numbers`
:   Results in the legend, beside the name of each group.

    - `True`: all available results.
    - `False`: names only.
    - One result: `"events"` (subjects with the event), `"competing"` (subjects with a competing event)
      or `"at"` (the cumulative incidence at the time of `at`).
    - A list of these, in the order to show, for example `["at", "events"]`.
    - A dictionary with your own headings, for example `{"events": "Relapses / N"}`. The name of the
      result comes first, then your text.

`time_unit`
:   Unit of the time in the data: `"days"`, `"weeks"`, `"months"` or `"years"`. It labels the axis
    and sets suitable ticks, such as every 6 months. Default: the axis shows the label of the
    column.

`show_in`
:   Unit to convert the times to, for example `time_unit="days", show_in="months"`. Requires
    `time_unit`. A month has 30.4375 days, a year 365.25 days.

`confidence`
:   Confidence level, between 0 and 1: `confidence=0.90` gives 90% intervals. They are shown with
    `bands=True` and with `at`.

## Examples

The subjects of `liver` were followed for years. Some died, and some received a transplant
first. In the study of `adsl`, the subjects took placebo, a low or a high dose for up to 6
months, and many stopped early. `DCSREAS` is the reason, and `TRTDURD` the number of days on
treatment.

```python
import pandas as pd
import tabsummary as ts

liver = pd.read_csv("data/liver.csv")
adsl = pd.read_csv("data/adsl.csv")
```

### `event=` and `competing=`: event and competing event

A subject with a transplant can no longer die with the original liver, so the transplant is a
competing event. All other subjects were alive when last seen and are censored:

```python
ts.plot.cumulative_incidence(
    liver,
    time="days",
    event={"outcome": "died"},
    competing={"outcome": "transplant"},
)
```

Your own names appear in the figure and its notes:

```python
death = {"Death": {"outcome": "died"}}
transplant = {"Transplant": {"outcome": "transplant"}}
ts.plot.cumulative_incidence(liver, time="days", event=death, competing=transplant)
```

A dictionary for `time` sets the label of the axis:

```python
ts.plot.cumulative_incidence(
    liver,
    time={"days": "Days since the patient joined the study"},
    event=death,
    competing=transplant,
)
```

### `time_unit=` and `show_in=`: convert days to months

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

Gray's test compares the groups. It corresponds to the log-rank test for survival curves:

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

### With `ts.subject_data`

`ts.subject_data` contains the subjects and their treatment. Several values can form one
competing event:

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
    "event": {"Discontinued due to an adverse event": {"DCSREAS": "Adverse event"}},
    "competing": {"Discontinued for another reason": {"DCSREAS": other}},
    "time_unit": "days",
    "x_axis": {"ticks": "every 28", "max": 196},
}
safety.plot.cumulative_incidence(**stop)
```

### `at=`: the incidence at a fixed time

```python
safety.plot.cumulative_incidence(at=84, **stop)
```

### `legend_numbers=`: statistics in the legend

Possible values are `"events"`, `"competing"` and `"at"`, in any order:

```python
safety.plot.cumulative_incidence(at=84, legend_numbers=["at", "events"], **stop)
```

A string shows a single number:

```python
safety.plot.cumulative_incidence(legend_numbers="competing", **stop)
```

`False` shows only the names:

```python
safety.plot.cumulative_incidence(legend_numbers=False, **stop)
```

### `x_axis=`, `y_axis=` and `numbers_below=`: the axes and the numbers

The vertical axis is in percent, so write 20 for 20%, not 0.2. `"max"` in `x_axis` only shortens the
picture. All results still use all data.

`"at risk"` is the number of subjects just before this time. `"events"` and `"censored"` are the numbers up to
and including this time. Subjects with a competing event are in neither row. Their total is in the legend:

```python
ts.plot.cumulative_incidence(
    liver,
    by="treatment",
    numbers_below=["at risk", "events", "censored"],
    y_lines={20: "One in five"},
    x_axis={"max": 96},
    **waiting,
)
```

### `test=`: remove the p-value

```python
safety.plot.cumulative_incidence(test=False, **stop)
```

### `bands=`: confidence bands

```python
ts.plot.cumulative_incidence(liver, by="treatment", bands=True, **waiting)
```

### `bars_at=`: intervals at chosen times

```python
ts.plot.cumulative_incidence(liver, by="treatment", bars_at=[24, 48, 72], **waiting)
```

### `confidence=`: the confidence level

The level applies to the bands and to the interval in the legend:

```python
ts.plot.cumulative_incidence(liver, bands=True, at=60, confidence=0.90, **waiting)
```

### `competing_curves=`: draw the competing event

The thin lines show the competing event:

```python
ts.plot.cumulative_incidence(liver, by="treatment", competing_curves=True, **waiting)
```

### `empty=`: count empty cells as no event

`DCSREAS` is empty for the subjects who completed the study. By default, a note reports the
empty cells. `empty="no"` states that these subjects did not have the event, and the note is
omitted:

```python
safety.plot.cumulative_incidence(empty="no", **stop)
```

### Errors

Without a competing event, use `ts.plot.survival`:

```{.python .error}
ts.plot.cumulative_incidence(liver, time="days", event={"outcome": "died"})
```

A percent at a certain time requires the time:

```{.python .error}
safety.plot.cumulative_incidence(legend_numbers=["events", "at"], **stop)
```
