{{signature}}

A rate is a fair comparison if the treatments were observed for different lengths of time.

| `count=` | What it counts | The time |
|---|---|---|
| `"subjects"` | Subjects with at least one event. Also called exposure-adjusted incidence rate | The full time of each subject. With `until`, the time to the first event |
| `"events"` | All events, also repeated ones. Also called exposure-adjusted event rate | The full time of each subject |

## See also

| | |
|---|---|
| [`Table.add_count`](add_count.md) | Percentages instead of rates |
| [`Table.add_comparison`](add_comparison.md) | Rate ratio and rate difference |
| [`Table.add_survival`](add_survival.md) | Time to an event with Kaplan-Meier |
| [Adverse events and other events](../../guide/events.md) | User guide |

## Parameters

`variables`
:   Column to count, with a row for each value, for example `add_rate("AEDECOD", ...)`. Several stand below each
    other. Without a column, only with a `label`, one row counts all records that meet `where`.

`inside`
:   The column in which this one stands, for example `inside="AEBODSYS"`. A list has the outermost one first.

`rows`
:   Several rows in one call, each with its text and its condition, for example
    `rows={"Any event": {}, "Serious": {"AESER": "Y"}}`.

`label`
:   Text of the row, for example `label="Any adverse event"`. With a column, it replaces the heading above its
    values, and `label=""` leaves the heading out.

`count`
:   What is counted: `"subjects"` or `"events"`. Needed, because both are common and the numbers differ. The table
    above says what each of them means, and a note below your table names it.

`time`
:   Column of the subjects with the time under observation, for example `time="TRTDURD"`, the days on treatment.
    Needed. Subjects without an event count with their time too, so the column must stand in the data of
    `ts.subject_data`.

    Subjects without a time are left out of the rates, and a note counts them. A time of 0 is possible, a negative
    one raises an error.

    With `inside="SEX"`, the rows of the women have the time of the women only.

`time_unit`
:   Unit of `time` and `until`: `"hours"`, `"days"`, `"weeks"`, `"months"` or `"years"`. Needed. A year has 365.25
    days or 12 months.

`until`
:   Column of the events with the day of the event, counted from the start of the observation, for example
    `until="ASTDY"`. The time of a subject then ends at the first event of the row. Only with
    `count="subjects"`, and in the same unit as `time`.

    An event after the end uses the full time, and a note counts these events. An event without a day, or before
    the first dose, raises an error: choose the events with `where`. Default: the full time always counts.

`per`
:   What the rate refers to: a number and a unit, for example `per="100 years"`, `per="1000 days"` or `per="24 hours"`. A
    larger number avoids rates such as 0.02 for rare events.

`stats`
:   What stands in the cells.

    - `"rate (ci)"`: rate with its 95% confidence interval. The level and the method stand in the word, for example
      `"rate (90% byar ci)"`. [All methods](#the-interval-of-a-rate).
    - `"n"` or `"n (%)"`: subjects with an event.
    - `"events"`: number of events.
    - `"years"`: the time at risk, so that a reader can check the rate.
    - `"at risk"`: number of subjects with a known time.
    - Your own decimals, for example `"{rate:.1f}"`.

    A list gives one row for each entry, or one column for each with `columns="statistics"` in the
    [table](../table.md).

`where`
:   Counts only these records in this row, for example `where={"AESER": "Y"}`. With `until`, the time then ends at
    the first of these events. Default: all records of the table.

`at_least`
:   Prints only rows that reach this limit in at least one treatment: a percentage of the subjects such as
    `"5%"`, a number of subjects such as `10`, or a function, as in [`add_count`](add_count.md). It is a limit for
    the subjects, never for the rate. Default: all rows.

`sort`
:   `"frequency"` prints the row with the most subjects first, and the heading of a treatment, such as
    `"High Dose"`, the row with the most subjects there. With `count="events"` it is the row with the most events. Classes
    that `levels` puts in order keep this order, and only the rows inside them are sorted. Default: the order of `levels`,
    or the order of the data.

## Examples

`adsl` has the days on treatment in `TRTDURD`, and `adae` the day on which each event started in `ASTDY`:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", labels={"TRTDURD": "time on treatment"}
)
events = safety.table(
    adae, where={"TRTEMFL": "Y"}, labels={"AEDECOD": "Preferred term"}
)
```

### All events per 100 years

```python
events.add_rate(
    "AEDECOD", count="events", time="TRTDURD", time_unit="days", at_least="20%"
)
```

### `rows=`: several kinds of events

```python
events.add_rate(
    rows={
        "Any adverse event": {},
        "Severe": {"AESEV": "SEVERE"},
        "Related to treatment": {"AEREL": ["POSSIBLE", "PROBABLE"]},
    },
    count="events",
    time="TRTDURD",
    time_unit="days",
)
```

`{}` has no condition, so this row counts all events.

### `inside=`: preferred terms within their class

```python
events.add_rate(
    "AEDECOD",
    inside="AEBODSYS",
    count="events",
    time="TRTDURD",
    time_unit="days",
    stats="rate",
    at_least="10%",
    label="",
)
```

### `until=`: the time to the first event

```python
first = {"count": "subjects", "time": "TRTDURD", "time_unit": "days", "until": "ASTDY"}
(
    events.add_rate(label="Any adverse event", **first)
    .add_rate(label="Severe", where={"AESEV": "SEVERE"}, **first)
)
```

`first` is a dictionary with the words that both steps share. `**first` passes them on.

### `stats=`: the parts of the rate

```python
events.add_rate(
    label="Any adverse event", stats=["n", "at risk", "years", "rate (ci)"], **first
)
```

### `per=` and `sort=`

```python
events.add_rate(
    "AEDECOD",
    count="events",
    time="TRTDURD",
    time_unit="days",
    per="1000 days",
    stats=["events", "{rate:.1f}"],
    at_least="20%",
    sort="High Dose",
)
```

### The interval of a rate

```python
events.add_rate(
    label="Any adverse event",
    count="events",
    time="TRTDURD",
    time_unit="days",
    stats="rate (90% byar ci)",
)
```

| Word | Method |
|---|---|
| `exact` | From the Poisson distribution, the default. Never too narrow |
| `byar` | An approximation that is close to the exact method |
| `log` | Normal approximation of the logarithm of the rate |
| `normal` | Normal approximation. Inaccurate for few events |

These intervals assume that the events of one subject are independent. If a few subjects have most of the events, the
interval of `count="events"` is too narrow.

### Errors

Nobody says what is counted:

```{.python .error}
events.add_rate("AEDECOD", time="TRTDURD", time_unit="days")
```

The time stands in the events, so the time of subjects without an event is unknown:

```{.python .error}
events.add_rate("AEDECOD", count="events", time="ASTDY", time_unit="days")
```

`until` with all events:

```{.python .error}
events.add_rate(
    "AEDECOD", count="events", time="TRTDURD", time_unit="days", until="ASTDY"
)
```
