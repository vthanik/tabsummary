{{signature}}

## See also

| | |
|---|---|
| [`plot.profile`](profile.md) | One patient with laboratory values, doses and events |
| [`plot.swimmer`](swimmer.md) | One lane for each patient of a group |
| [`counts`](../counts.md) | How many patients had each adverse event |
| [One patient](../../guide/figures/one-subject.md) | The guide to these figures |

## Parameters

`data`
:   The table with the patients, or the table with the bars. After `ts.subject_data` you can leave
    it out, and name the tables in `bars=`.

`subject`
:   Which patient to show.

    - One id: `subject="01-701-1211"`.
    - A list, `subject=["01-718-1170", "01-717-1174"]`: one page for each patient. Colors mean the
      same on all pages.

    Write the id as it is in your data. The group of the patient stands beside it in the heading.
    You can leave `subject=` out only if there is one patient in the data.

`bars`
:   What to draw. Each row of the table is one bar.

    - One kind of bar: `bars={"data": adae, "start": "ASTDY", "end": "AENDY", "text": "AEDECOD"}`.
    - Several kinds: give each a name, `bars={"Adverse events": {...}, "Medicines": {...}}`. The
      name stands above its bars.

    The words of a dictionary:

    - `"start"` and `"end"`: the columns with the first and the last day. At least one must be
      there. An empty end gives an arrow to the right, an empty start an arrow to the left.
    - `"text"`: the column with the name beside the bar. Bars with the same name share a line, if
      they do not cover each other.
    - `"color"`: a column. Each of its values gets a color. Severity goes from light to dark.
    - `"data"`: the table with the bars, if it is another one than `data`.
    - `"where"`: which of its rows, `{"AESER": "Y"}`.
    - `"id"`: the column with the patient, if this table calls it something else.

    Without `"color"` the bars are grey. The same bar in several rows is drawn once. A row without
    start and end is not drawn, and a note counts it.

`time_unit`
:   The unit of the time in your data: `"days"`, `"weeks"`, `"months"` or `"years"`. If you leave it
    out: `"days"`.

    With days, a bar goes from the start of its first day to the end of its last day, so an event of
    one day has a length too. Day 1 is the first day, and there is no day 0. `None` changes nothing
    and calls the axis "Time".

`show_in`
:   The unit that the reader sees, if it is another one: `show_in="weeks"`. It takes the same four
    words. A month has 30.4375 days and a year 365.25 days. The days of `marks=` are changed too.

    Numbers in `x_axis=` and `x_lines=` are in the unit that the reader sees.

## Examples

The data are from a public CDISC study. `adsl` has one row for each patient. `adae` has one row for
each adverse event, with its first day in `ASTDY` and its last day in `AENDY`. Day 1 is the first
day of the treatment. `adlb` has the laboratory values.

```python
import pandas as pd
import tabular_summary as ts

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

### `subject=` and `bars=`: the adverse events of one patient

`bars=` names the table and its columns. `"text"` is the name beside the bar. An arrow at the right
says that no end is recorded:

```python
events = {"data": adae, "start": "ASTDY", "end": "AENDY", "text": "AEDECOD"}
safety.plot.timeline("01-701-1211", bars=events)
```

Without `ts.subject_data`, name the column with the patient. If the bars are in the same table,
leave `"data"` out:

```python
ts.plot.timeline(
    adae,
    "01-701-1211",
    id="USUBJID",
    bars={"start": "ASTDY", "end": "AENDY", "text": "AEDECOD"},
)
```

### `bars=`, `"color"`: a color for each value

Mild, moderate and severe have their own colors, from light to dark:

```python
safety.plot.timeline(subject="01-701-1211", bars=events | {"color": "AESEV"})
```

### `colors=` and `levels=`: your own colors, order and names

```python
safety.plot.timeline(
    subject="01-701-1211",
    bars=events | {"color": "AESEV"},
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    colors={"Mild": "#cfe0f3", "Moderate": "#7aa6d8", "Severe": "#1d4e9e"},
)
```

### `bars=`, `"where"`: only some of the bars

```python
safety.plot.timeline(
    subject="01-701-1211",
    bars=events | {"where": {"AESEV": ["MODERATE", "SEVERE"]}},
)
```

### `bars=` with several parts

Give each part a name. The study has no days for the medicines, so these three are made up. `"id"`
names the patient in a table that calls it something else:

```python
medicines = pd.DataFrame({
    "patient_no": ["01-701-1211"] * 3,
    "medicine": ["Ibuprofen", "Paracetamol", "Paracetamol"],
    "first_day": [7, 16, 40],
    "last_day": [14, 20, 44],
})
safety.plot.timeline(
    subject="01-701-1211",
    bars={
        "Adverse events": events | {"color": "AESEV"},
        "Medicines": {
            "data": medicines,
            "id": "patient_no",
            "start": "first_day",
            "end": "last_day",
            "text": "medicine",
        },
    },
)
```

### A list in `subject=`: one page for each patient

```python
safety.plot.timeline(
    subject=["01-718-1170", "01-717-1174"], bars=events | {"color": "AESEV"}
)
```

### `marks=`: events of one day

They stand in a lane at the top. The name that you write is the name in the legend. `"day"` is the
column with the day. A mark without `"day"` stands on the last day of the figure:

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

`"where"` chooses the rows, and `"keep"` only the `"first"` or the `"last"` day. `"split"` gives
each value of a column its own symbol. `"fill": False` gives an empty symbol:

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

[All words of `marks=`](swimmer.md#marks-day-an-event-on-its-day)

### `x_axis=`: the time before day 1

The figure begins at day 1. What started before gets an arrow at the left, and what ended before is
not shown:

```python
safety.plot.timeline(subject="01-702-1082", bars=events)
```

`"min"` shows the days before too:

```python
safety.plot.timeline(
    subject="01-702-1082", bars=events, x_axis={"min": -28, "ticks": "every 14"}
)
```

### `x_lines=`: a line with a text

```python
safety.plot.timeline(
    subject="01-702-1082", bars=events, x_lines={80: "Last day of the drug"}
)
```

### `time_unit=` and `show_in=`: weeks instead of days

`time_unit=` is the unit of your data, and `"days"` if you leave it out. `show_in=` is the unit that
you want to see. Both can be `"days"`, `"weeks"`, `"months"` or `"years"`:

```python
safety.plot.timeline(
    subject="01-702-1082", bars=events, time_unit="days", show_in="weeks"
)
```

[All words that figures share](index.md#words-of-all-figures)

### When something is wrong

An id that is not in the data stops, and the message shows the nearest one:

```{.python .error}
safety.plot.timeline(subject="01-701-1212", bars=events)
```

The figure cannot guess which columns are the days:

```{.python .error}
safety.plot.timeline(subject="01-701-1211", bars={"data": adae, "text": "AEDECOD"})
```
