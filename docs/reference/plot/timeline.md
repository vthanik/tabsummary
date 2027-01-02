{{signature}}

## See also

| | |
|---|---|
| [`plot.profile`](profile.md) | Values, doses and events of one subject |
| [`plot.swimmer`](swimmer.md) | One lane for each subject, with treatment and events |
| [`Table.add_count`](../table/add_count.md) | Number of subjects with an event |
| [Change a figure](../figure.md) | Colors, symbols, axes and size: a method for each part |
| [Individual patients](../../guide/figures/one-subject.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with the subjects, or with the bars. After `ts.subject_data`, you can leave it out
    and name the data frames in `bars`.

`subject`
:   Id of the subject, as in the data, for example `subject="01-701-1211"`. A list of ids, for example
    `["01-718-1170", "01-717-1174"]`, makes a picture for each, with the same colors. The group of the
    subject is shown in the label. You can leave it out only if the data contain a single subject.

`bars`
:   What to draw. Each row of the data frame is a bar.

    - One type of bar: a dictionary with the variables, for example `bars={"data": adae, "start":
      "ASTDY", "end": "AENDY", "text": "AEDECOD"}`.
    - Several types: a dictionary with a label for each, for example `bars={"Adverse events": {...},
      "Medications": {...}}`.

    The keys of the dictionary for one type:

    - `"start"` and `"end"`: variables with the first and the last day. At least one is required. An
      empty end or start is drawn as an arrow.
    - `"text"`: variable with the name beside the bar. Bars with the same name share a row if they do
      not overlap.
    - `"color"`: variable whose values set the color. Severity is drawn from light to dark. Default:
      gray.
    - `"data"`: data frame with the bars. Default: `data`.
    - `"where"`: condition that selects rows, for example `{"AESER": "Y"}`.
    - `"id"`: the subject variable of `"data"`, if it has another name there.

    If the variables contain dates, the axis is a [calendar](../../guide/figures.md#dates-on-an-axis) that
    starts at the first date. The days in `marks` must be dates too.

    Duplicate bars are drawn once. A row without start and end is not drawn, and a note counts it.

`marks`
:   Events of a single day. For each, write a name and the variable with the day, for example
    `marks={"Death": "death_day"}`. Each event has its own row at the top. For events in another data
    frame, write a dictionary: [all words of `marks`](swimmer.md#marks-day-an-event-on-its-day). Without
    `"day"`, the symbol is on the last day that the bars of the subject contain.

`sort`
:   Order of the rows, by a rule. The rows of `marks` stay at the top.

    - `"start"`: the row that begins first is at the top. This is the default.
    - `"alphabetical"`: by the name beside the bar.
    - A dictionary, if `bars` has several labels, for example `sort={"Medications": "alphabetical"}`. The other
      labels keep the default.

`sort_by`
:   Order of the rows, by a variable of the bars. Write it in place of `sort`, not beside it.

    - One variable, for example `sort_by="AESEV"`, the severity, from mild to severe. The first bar of a
      row in this order decides its place. Rows without a value are last, and a note counts them. Equal rows stand in
      the order of their start.
    - A list, for example `sort_by=["AESEV", "AEDECOD"]`: by the first one, and then by the next.
    - A dictionary, if `bars` has several labels, for example `sort_by={"Adverse events": "AESEV"}`.

`ascending`
:   Direction of `sort` or `sort_by`. `True`, the default: the first day, the letter A or the smallest value is at the top.
    `False`: the last one. With a list in `sort_by`, one for each.

`time_unit`
:   Unit of the time in the data: `"days"`, `"weeks"`, `"months"` or `"years"`. With days, a bar
    includes its last day, and there is no day 0. `None` leaves the times as they are and labels the
    axis `Time`. [Where a day is drawn](#time_unit-where-a-day-is-drawn).

`display_unit`
:   Unit to convert the times to, for example `time_unit="days", display_unit="months"`. Requires
    `time_unit`. A month has 30.4375 days, a year 365.25 days. It also converts `marks`.

    `time_unit` and `display_unit` are not for dates.

`start`
:   Where the time axis begins, in the unit that is shown, for example `start=-28`, or a date,
    `start="2024-01-01"`. Default: day 1 or the first date, or the first event of `marks` if it is
    earlier. A bar that began before has an arrow. A bar that ended before is not drawn, and a note
    counts it.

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

`bars` defines the data frame and its variables. `"text"` is the name beside the bar. An arrow on
the right means that no end is recorded:

```python
events = {"data": adae, "start": "ASTDY", "end": "AENDY", "text": "AEDECOD"}
safety.plot.timeline(subject="01-701-1211", bars=events)
```

Without `ts.subject_data`, set `id` to the variable that identifies the subject. If the bars are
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

Mild, moderate and severe have their own colors from light to dark. `{**events, "color": "AESEV"}` is the
dictionary `events` with one more entry:

```python
safety.plot.timeline(subject="01-701-1211", bars={**events, "color": "AESEV"})
```

### `levels=`: order and names

`levels` renames the values of a variable, and sets their order. `group` sets the color of a value:

```python
plot = safety.plot.timeline(
    subject="01-701-1211",
    bars={**events, "color": "AESEV"},
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
)
plot = plot.group("Mild", color="#cfe0f3").group("Moderate", color="#7aa6d8")
plot.group("Severe", color="#1d4e9e")
```

### `sort=` and `sort_by=`: the order of the rows

A variable of the bars, here the severity, from mild to severe:

```python
safety.plot.timeline(
    subject="01-701-1211", bars={**events, "color": "AESEV"}, sort_by="AESEV"
)
```

`"alphabetical"` sorts by the names:

```python
safety.plot.timeline(subject="01-701-1211", bars=events, sort="alphabetical")
```

### `ascending=`: turn the order around

By default, the smallest is first. `ascending=False` puts the largest first, here the most severe events:

```python
safety.plot.timeline(
    subject="01-701-1211",
    bars={**events, "color": "AESEV"},
    sort_by="AESEV",
    ascending=False,
)
```

### `bars=`, `"where"`: select bars

```python
safety.plot.timeline(
    subject="01-701-1211",
    bars={**events, "where": {"AESEV": ["MODERATE", "SEVERE"]}},
)
```

### `bars=`: several types of bars

Write a label for each type. The study contains no days for the medications, so these three are
simulated. `"id"` is the subject variable if it has another name:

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
        "Adverse events": {**events, "color": "AESEV"},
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

### `subject=`: several subjects

A list makes a picture for each subject. In a report, each has its own page:

```python
safety.plot.timeline(
    subject=["01-718-1170", "01-717-1174"], bars={**events, "color": "AESEV"}
)
```

### `marks=`: events of a single day

Each event has a row at the top. `"day"` is the variable with the day. Without it, the symbol is on the
last day that the bars of the subject contain:

```python
safety.plot.timeline(
    subject="01-701-1211",
    bars=events,
    marks={
        "Blood test": {"data": adlb, "day": "ADY"},
        "Died": {"where": {"DTHFL": "Y"}},
    },
)
```

`"where"` selects the rows, and `"keep"` only the `"first"` or `"last"` day. `"split"` shows
each value of a variable with its own symbol. The method [`marks`](../figure.md) changes a symbol:

```python
high = {"PARAMCD": "BILI", "ANRIND": "HIGH", "ADY": ">0"}
plot = safety.plot.timeline(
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
            "data": adlb, "day": "ADY", "where": high, "keep": "first",
        },
    },
)
plot.marks(group="First high bilirubin", marker="open circle", color="black")
```

[All words of `marks`](swimmer.md#marks-day-an-event-on-its-day)

### `start=`: the time before day 1

By default, the figure starts at day 1. A bar that began earlier has an arrow on the left. One that ended
earlier is not shown, and a note counts it:

```python
safety.plot.timeline(subject="01-702-1082", bars=events)
```

`start` also shows the days before:

```python
safety.plot.timeline(subject="01-702-1082", bars=events, start=-28)
```

### Dates instead of days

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
).x_axis(ticks="every 2 weeks")
```

### A line at a day

[`add_refline`](../figure.md) draws a line, `x_axis` sets the ticks, and `stripes` helps the eye to stay
in a row:

```python
plot = safety.plot.timeline(subject="01-702-1082", bars=events)
plot = plot.add_refline(x=80, label="Last day of the drug")
plot.x_axis(ticks="every 28", label="Study day").stripes()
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
    time_unit="days",
)
```

With `time_unit=None`, the same bar goes from 5 to 7.

### `time_unit=` and `display_unit=`: another unit of time

`time_unit` is the unit in the data, by default `"days"`, and `display_unit` the one in the figure.
Both can be `"days"`, `"weeks"`, `"months"` or `"years"`:

```python
safety.plot.timeline(
    subject="01-702-1082", bars=events, time_unit="days", display_unit="weeks"
)
```

### Errors

An ID that is not in the data. The message suggests the closest one:

```{.python .error}
safety.plot.timeline(subject="01-701-1212", bars=events)
```

A variable that is not in the data frame of the bars:

```{.python .error}
safety.plot.timeline(subject="01-701-1211", bars=events, sort_by="SEVERITY")
```

The variables with the days are required:

```{.python .error}
safety.plot.timeline(subject="01-701-1211", bars={"data": adae, "text": "AEDECOD"})
```
