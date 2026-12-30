{{signature}}

## See also

| | |
|---|---|
| [`plot.profile`](profile.md) | Values, doses and events of one subject |
| [`plot.swimmer`](swimmer.md) | One lane for each subject, with treatment and events |
| [`counts`](../counts.md) | Number of subjects with an event |
| [Individual patients](../../guide/figures/one-subject.md) | User guide |

## Parameters

`data`
:   Data frame with the subjects, or with the bars. After `ts.subject_data`, you can leave it out
    and name the data frames in `bars`.

`subject`
:   Id of the subject, as in the data, for example `subject="01-701-1211"`. A list of ids, for example
    `["01-718-1170", "01-717-1174"]`, draws a page for each, with the same colors. The group of the
    subject is shown in the heading. You can leave it out only if the data contain a single subject.

`bars`
:   What to draw. Each row of the data frame is a bar.

    - One type of bar: a dictionary with the columns, for example `bars={"data": adae, "start":
      "ASTDY", "end": "AENDY", "text": "AEDECOD"}`.
    - Several types: a dictionary with a heading for each, for example `bars={"Adverse events": {...},
      "Medications": {...}}`.

    The keys of the dictionary for one type:

    - `"start"` and `"end"`: columns with the first and the last day. At least one is required. An
      empty end or start is drawn as an arrow.
    - `"text"`: column with the name beside the bar. Bars with the same name share a line if they do
      not overlap.
    - `"color"`: column whose values set the color. Severity is drawn from light to dark. Default:
      gray.
    - `"data"`: data frame with the bars. Default: `data`.
    - `"where"`: condition that selects rows, for example `{"AESER": "Y"}`.
    - `"id"`: the subject column of `"data"`, if it has another name there.

    If the columns contain dates, the axis is a [calendar](../../guide/figures.md#dates-on-an-axis) that
    starts at the first date. The days in `marks` must be dates too.

    Duplicate bars are drawn once. A row without start and end is not drawn, and a note counts it.

`time_unit`
:   Unit of the time in the data: `"days"`, `"weeks"`, `"months"` or `"years"`. With days, a bar
    includes its last day, and there is no day 0. `None` leaves the times as they are and labels the
    axis `Time`. [Where a day is drawn](#time_unit-where-a-day-is-drawn).

`show_in`
:   Unit to convert the times to, for example `time_unit="days", show_in="months"`. Requires
    `time_unit`. A month has 30.4375 days, a year 365.25 days. It also converts `marks`. Numbers in
    `x_axis` and `x_lines` are in the converted unit.

    `time_unit` and `show_in` are not for dates.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject. `adae` has one row
for each adverse event, with its first day in `ASTDY` and its last day in `AENDY`. Day 1 is the
first day of treatment. `adlb` contains the laboratory values.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"AESEV": "Severity"},
)
```

### `subject=` and `bars=`: the adverse events of one subject

`bars` defines the data frame and its columns. `"text"` is the name beside the bar. An arrow on
the right means that no end is recorded:

```python
events = {"data": adae, "start": "ASTDY", "end": "AENDY", "text": "AEDECOD"}
safety.plot.timeline("01-701-1211", bars=events)
```

Without `ts.subject_data`, set `id` to the column that identifies the subject. If the bars are
in the same data frame, leave out `"data"`:

```python
ts.plot.timeline(
    adae,
    "01-701-1211",
    id="USUBJID",
    bars={"start": "ASTDY", "end": "AENDY", "text": "AEDECOD"},
)
```

### `bars=`, `"color"`: a color for each value

Mild, moderate and severe have their own colors from light to dark:

```python
safety.plot.timeline(subject="01-701-1211", bars=events | {"color": "AESEV"})
```

### `colors=` and `levels=`: colors, order and names

```python
safety.plot.timeline(
    subject="01-701-1211",
    bars=events | {"color": "AESEV"},
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    colors={"Mild": "#cfe0f3", "Moderate": "#7aa6d8", "Severe": "#1d4e9e"},
)
```

### `bars=`, `"where"`: select bars

```python
safety.plot.timeline(
    subject="01-701-1211",
    bars=events | {"where": {"AESEV": ["MODERATE", "SEVERE"]}},
)
```

### `bars=` with several parts

Set a name for each section. The study contains no days for the medications, so these three are
simulated. `"id"` is the subject column if it has another name:

```python
medications = pd.DataFrame({
    "patient_no": ["01-701-1211"] * 3,
    "medication": ["Ibuprofen", "Paracetamol", "Paracetamol"],
    "first_day": [7, 16, 40],
    "last_day": [14, 20, 44],
})
safety.plot.timeline(
    subject="01-701-1211",
    bars={
        "Adverse events": events | {"color": "AESEV"},
        "Medications": {
            "data": medications,
            "id": "patient_no",
            "start": "first_day",
            "end": "last_day",
            "text": "medication",
        },
    },
)
```

### A list in `subject=`: one page for each subject

```python
safety.plot.timeline(
    subject=["01-718-1170", "01-717-1174"], bars=events | {"color": "AESEV"}
)
```

### `marks=`: single-day events

Marks are drawn in a lane at the top. The key of the dictionary is the name in the legend.
`"day"` is the column with the day. Without it, the mark is placed on the last day that the bars of the
subject contain:

```python
safety.plot.timeline(
    subject="01-701-1211",
    bars=events,
    marks={
        "Blood test": {"data": adlb, "day": "ADY", "symbol": "triangle"},
        "Died": {"where": {"DTHFL": "Y"}, "symbol": "square", "color": "black"},
    },
)
```

`"where"` selects the rows, and `"keep"` only the `"first"` or `"last"` day. `"split"` shows
each value of a column with its own symbol. `"fill": False` draws an open symbol:

```python
safety.plot.timeline(
    subject="01-701-1239",
    bars=events,
    marks={
        "ALT": {
            "data": adlb,
            "day": "ADY",
            "where": {"PARAMCD": "ALT", "ADY": ">0"},
            "split": "ANRIND",
        },
        "First high bilirubin": {
            "data": adlb,
            "day": "ADY",
            "where": {"PARAMCD": "BILI", "ANRIND": "HIGH", "ADY": ">0"},
            "keep": "first",
            "symbol": "circle",
            "color": "black",
            "fill": False,
        },
    },
)
```

[All keys of `marks`](swimmer.md#marks-day-an-event-on-its-day)

### `x_axis=`: the time before day 1

By default, the figure starts at day 1. A bar that began earlier has an arrow on the left. One that ended
earlier is not shown, and a note counts it:

```python
safety.plot.timeline(subject="01-702-1082", bars=events)
```

`"min"` also shows the days before:

```python
safety.plot.timeline(
    subject="01-702-1082", bars=events, x_axis={"min": -28, "ticks": "every 14"}
)
```

With dates, the axis is a calendar and starts at the first date. The data are made up:

```python
medication = pd.DataFrame({
    "patient": "P-1",
    "name": ["Paracetamol", "Amoxicillin", "Metformin"],
    "start": pd.to_datetime(["2024-01-22", "2024-02-26", "2024-01-08"]),
    "end": pd.to_datetime(["2024-02-02", "2024-03-06", None]),
})
ts.plot.timeline(
    medication,
    id="patient",
    bars={"start": "start", "end": "end", "text": "name"},
    x_axis={"ticks": "every 2 weeks"},
)
```

### `x_lines=`: a reference line

```python
safety.plot.timeline(
    subject="01-702-1082", bars=events, x_lines={80: "Last day of the drug"}
)
```

### `time_unit=`: where a day is drawn

Day 1 is the space from 0 to 1 on the axis, and day 5 the space from 4 to 5. A bar from day 5 to day 7
therefore goes from 4 to 7. A symbol or a line for day 5 stands at 5, the end of that day:

```python
rash = pd.DataFrame({"id": ["A"], "first": [5], "last": [7], "name": ["Rash"]})
ts.plot.timeline(
    rash,
    id="id",
    bars={"start": "first", "end": "last", "text": "name"},
    marks={"First day": {"day": "first"}},
)
```

With `time_unit=None`, the same bar goes from 5 to 7.

### `time_unit=` and `show_in=`: weeks instead of days

`time_unit` is the unit of your data, by default `"days"`, and `show_in` the unit of the axis.
Both can be `"days"`, `"weeks"`, `"months"` or `"years"`:

```python
safety.plot.timeline(
    subject="01-702-1082", bars=events, time_unit="days", show_in="weeks"
)
```

[Shared parameters of all figures](index.md#shared-parameters)

### Errors

An ID that is not in the data. The message suggests the closest one:

```{.python .error}
safety.plot.timeline(subject="01-701-1212", bars=events)
```

The columns with the days are required:

```{.python .error}
safety.plot.timeline(subject="01-701-1211", bars={"data": adae, "text": "AEDECOD"})
```
