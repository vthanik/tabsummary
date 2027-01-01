{{signature}}

Each subject has one time: until the event, or until the last contact if the event did not happen. Subjects without
the event are censored. The method uses their time as far as it is known.

## See also

| | |
|---|---|
| [`Table.add_comparison`](add_comparison.md) | Hazard ratio, log-rank test, difference at a time |
| [`Table.add_model`](add_model.md) | Cox model with several predictors |
| [`plot.survival`](../plot/survival.md) | Draw the curves |
| [Survival analysis](../../guide/survival.md) | User guide |

## Parameters

`time`
:   Column with the time to the event, or to the last contact of a subject without it, for example
    `time="days"`. It holds numbers from 0 upwards. Needed.

    Its label stands above the median, for example with `labels={"AVAL": "Overall survival"}` in the
    [table](../table.md).

`time_unit`
:   Unit of the time in the data, for example `time_unit="days"`. Needed. It stands in the labels, such as
    "At 180 days". Any other text, such as `"cycles"`, prints as it is.

`show_in`
:   Unit that prints, if it is another one: `"days"`, `"weeks"`, `"months"` or `"years"`. A month has 30.4375 days
    and a year 365.25 days, and a note says so. The times in `at` and in `"mean time to 12"` are then in this unit
    too. Default: the unit of the data.

`event`
:   What means that the event happened. Needed. All other subjects are censored.

    - One value, for example `{"died": 1}`. In ADaM data `CNSR` is 0 for an event: `{"CNSR": 0}`.
    - One of several values, for example `{"outcome": ["died", "transplant"]}`.
    - Several columns: all conditions must be true.

    Look at the row of the events in your table. A number that is far too high means that 0 and 1 are the wrong way
    round. Subjects without a time, or with an empty cell in this column, are excluded, and a note counts them.

`at`
:   Times with a row of their own, in the unit that prints.

    - One number or a list, for example `at=365` or `at=[6, 12]`.
    - Equal steps up to the last time of the data, for example `at="every 6"`. 0 is not included.
    - Equal steps from one time to another, for example `at="0 to 24 by 6"`. Both ends are included.

    A time after the last follow-up of a treatment prints NE. Default: no such rows.

`stats`
:   The rows, as one text, a list, or a dictionary with your own labels.

    - `"events (%)"`, `"censored (%)"`: number and percentage of subjects with and without the event.
      `"events/n"` prints the events and the number of subjects.
    - `"median (ci)"`, `"q1, q3"`: times at which half, a quarter and three quarters had the event. NE if the curve
      does not go down so far.
    - `"min, max"`: shortest and longest time. A plus sign marks a censored one.
    - `"follow-up"`: median follow-up time, from the reverse Kaplan-Meier method.
    - `"mean time to 12 (ci)"`: mean event-free time up to 12, that is, the area under the curve.
    - `"event-free (ci)"` or `"event-free (se)"`: percentage without the event at each time in `at`.
    - `"at risk"`: subjects under observation at each time in `at`.
    - `"cumulative events"`: subjects with the event up to each time in `at`.

    The interval is a 95% interval. Another level stands in the word, for example `"median (90% ci)"`. Default:
    events, censored, median and quartiles, and `"event-free (ci)"` if there are times in `at`.

## Examples

`lung` is a published study of 228 patients with lung cancer, one row for each patient:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
patients = ts.table(lung, id="row", columns="sex", labels={"days": "Survival"})
```

### `time=`, `time_unit=` and `event=`

```python
patients.add_survival(time="days", time_unit="days", event={"died": 1})
```

### `show_in=` and `at=`: months, and the percentage alive

The data are in days, and the table is in months. The times in `at` are then months too:

```python
patients.add_survival(
    time="days", time_unit="days", show_in="months", event={"died": 1}, at=[6, 12]
)
```

### `stats=`: choose the rows

```python
patients.add_survival(
    time="days",
    time_unit="days",
    show_in="months",
    event={"died": 1},
    stats=["events/n", "median (90% ci)", "min, max", "follow-up", "mean time to 12 (ci)"],
)
```

### A row for each time

With `"statistics"` in `columns` the numbers of each time stand beside each other:

```python
(
    ts.table(lung, id="row", columns=["sex", "statistics"]).add_survival(
        time="days",
        time_unit="days",
        event={"died": 1},
        at="every 180",
        stats=["at risk", "cumulative events", "event-free (ci)"],
    )
)
```

### A study with two endpoints

`adtte` has two rows for each subject of a simulated cancer trial: overall survival and survival without
progression. `CNSR` is 0 for an event. One section for each endpoint keeps them apart:

```python
adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"ITTFL": "Y"})
(
    efficacy.table(adtte, sections="PARAM", labels={"AVAL": "Time"})
    .add_survival(time="AVAL", time_unit="months", event={"CNSR": 0}, at=12)
    .add_comparison("hazard ratio (ci)", "p-value", to="Chemotherapy")
)
```

### Methods

- The intervals of the median and of the percentages use the log-log transformation, as SAS does by default. The
  limits then stay between 0 % and 100 %. The R package `survival` uses the logarithm by default, so its limits
  differ a little. The estimates are the same.
- The standard error comes from the formula of Greenwood.
- The interval of the mean time is a Wald interval.

### Errors

Nobody says what the event is:

```{.python .error}
patients.add_survival(time="days", time_unit="days")
```

A mean time without its end:

```{.python .error}
patients.add_survival(
    time="days", time_unit="days", event={"died": 1}, stats="mean time (ci)"
)
```

Two endpoints of one subject in the same place:

```{.python .error}
print(
    efficacy.table(adtte).add_survival(
        time="AVAL", time_unit="months", event={"CNSR": 0}
    )
)
```
