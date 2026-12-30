{{signature}}

## See also

| | |
|---|---|
| [`plot.timeline`](timeline.md) | Events of one subject over time |
| [`plot.lines`](lines.md) | One line for each subject |
| [`plot.hys_law`](hys_law.md) | ALT or AST against bilirubin, to detect liver injury |
| [Individual patients](../../guide/figures/one-subject.md) | User guide |

## Parameters

`data`
:   Data frame with the subjects, or the one that the panels use. After `ts.subject_data`, you can
    leave it out and name the data frames in `panels`.

`subject`
:   Id of the subject, as in the data, for example `subject="01-701-1239"`. A list of ids, for example
    `["01-701-1239", "01-709-1102"]`, draws a page for each. The group of the subject is shown in the
    heading. You can leave it out only if the data contain a single subject.

`time_unit`
:   Unit of the time in the data: `"days"`, `"weeks"`, `"months"` or `"years"`. With days, a bar
    includes its last day, and there is no day 0. `None` leaves the times as they are and labels the
    axis `Time`. [Where a day is drawn](timeline.md#time_unit-where-a-day-is-drawn).

`show_in`
:   Unit to convert the times to, for example `time_unit="days", show_in="months"`. Requires
    `time_unit`. A month has 30.4375 days, a year 365.25 days. All panels share this axis. Numbers
    in `x_axis` and `x_lines` are in the converted unit.

`panels`
:   Panels of the figure, from top to bottom. The key is the heading, the value a dictionary with
    the columns, for example `panels={"ALT (U/L)": {"data": adlb, "value": "AVAL", "day": "ADY"}}`.
    Here, `AVAL` is the column with the measured value, and `ADY` the one with the day. In other
    figures, `panels` is a single column.

    The columns determine what is drawn:

    - `"value"` and `"day"`: a line with points, for a laboratory value.
    - `"value"`, `"start"` and `"end"`: bars with the height of the value, for doses.
    - `"start"` and `"end"`: horizontal bars, for adverse events. `"text"` is the column with their
      names.
    - `"day"` alone: a symbol on each day, for visits or a response.

    Optional keys:

    - `"data"`: data frame of the panel. Default: `data`.
    - `"where"`: condition that selects rows, for example `{"PARAMCD": "ALT"}`.
    - `"id"`: the subject column of `"data"`, if it has another name there.
    - `"color"`: column whose values set the color. In a panel with lines, each value has its own
      line.
    - `"low"` and `"high"`: limits of the normal range, each a column or a number. Requires `"day"`.
      Values above or below are drawn as triangles.
    - `"text"`: column printed beside each point or symbol, for example the values themselves.
    - `"y_axis"` and `"y_lines"`: the vertical axis and the reference lines of the panel, written as
      [in all figures](index.md#shared-parameters).

    A bar without an end is drawn as an arrow. A row without a day or a value is not drawn, and a
    note counts it.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, `adlb` one row for
each laboratory value, and `adae` one row for each adverse event. The days are counted from the
first dose. The subject in the examples had a high ALT, a liver enzyme, and a high bilirubin.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"AESEV": "Severity", "ANRIND": "Range"},
)
```

### `subject=` and `panels=`: a value over time

Each panel has a name and defines the columns to use. `"value"` and `"day"` together draw a line
with points:

```python
alt = {"data": adlb, "where": {"PARAMCD": "ALT"}, "value": "AVAL", "day": "ADY"}
safety.plot.profile("01-701-1239", panels={"ALT (U/L)": alt})
```

Without `ts.subject_data`, set `id` to the column that identifies the subject. If the values are
in the same data frame, leave out `"data"`:

```python
ts.plot.profile(
    adlb,
    "01-701-1239",
    id="USUBJID",
    panels={"ALT (U/L)": {"where": {"PARAMCD": "ALT"}, "value": "AVAL", "day": "ADY"}},
)
```

### `"low"` and `"high"`: the normal range

Each limit is a column or a number. The normal range is shaded, and values outside have another
symbol:

```python
safety.plot.profile(
    subject="01-701-1239",
    panels={
        "ALT (U/L)": alt | {"low": 0, "high": "ANRHI"},
        "Bilirubin (umol/L)": alt | {"where": {"PARAMCD": "BILI"}, "high": "ANRHI"},
        "Potassium (mmol/L)": alt | {"where": {"PARAMCD": "K"}, "low": 3.5, "high": 5},
    },
)
```

### `"text"`: the values beside the points

It names a column, here the one that is drawn. A note counts the points without room for their
text:

```python
safety.plot.profile(
    subject="01-701-1239",
    panels={"ALT (U/L)": alt | {"high": "ANRHI", "text": "AVAL"}},
)
```

### `"start"` and `"end"`: periods

They draw bars, and `"text"` is the label above each bar. An arrow means that no end is
recorded:

```python
events = {"data": adae, "start": "ASTDY", "end": "AENDY", "text": "AEDECOD"}
safety.plot.profile(
    subject="01-701-1239",
    panels={"ALT (U/L)": alt | {"high": "ANRHI"}, "Adverse events": events},
)
```

### `"value"` with `"start"` and `"end"`: doses

They draw bars with the height of the value. The study data contain no doses, so these are
simulated. `"id"` is the subject column if it has another name:

```python
doses = pd.DataFrame({
    "patient_no": ["01-701-1239"] * 3,
    "first_day": [1, 15, 169],
    "last_day": [14, 168, 181],
    "mg": [54, 81, 54],
})
dose = {
    "data": doses,
    "id": "patient_no",
    "start": "first_day",
    "end": "last_day",
    "value": "mg",
}
safety.plot.profile(
    subject="01-701-1239",
    panels={"Dose (mg)": dose, "ALT (U/L)": alt | {"high": "ANRHI"}},
)
```

### `"day"` alone: single-day events

It draws a symbol on each day:

```python
visits = {"data": adlb, "day": "ADY"}
safety.plot.profile(
    subject="01-701-1239", panels={"Blood tests": visits, "ALT (U/L)": alt}
)
```

### `"color"`: a color for each value of a column

`"color"` works in every kind of panel. For bars:

```python
safety.plot.profile(
    subject="01-701-1239", panels={"Adverse events": events | {"color": "AESEV"}}
)
```

For symbols:

```python
result = {"data": adlb, "where": {"PARAMCD": "ALT"}, "day": "ADY", "color": "ANRIND"}
safety.plot.profile(
    subject="01-701-1239", panels={"ALT result": result, "ALT (U/L)": alt}
)
```

For lines. Here, two tests share an axis, because each value is divided by its upper limit of
normal:

```python
adlb["TIMES"] = adlb["AVAL"] / adlb["ANRHI"]
liver = {
    "data": adlb,
    "where": {"PARAMCD": ["ALT", "BILI"]},
    "value": "TIMES",
    "day": "ADY",
    "color": "PARAMCD",
}
safety.plot.profile(
    subject="01-701-1239",
    panels={"Value / upper limit": liver},
    levels={"PARAMCD": {"ALT": "ALT", "Bilirubin": "BILI"}},
)
```

### `"y_axis"` and `"y_lines"`: the axis of one panel

Both keys belong inside the panel:

```python
scale = {"y_axis": {"min": 0, "max": 3}, "y_lines": {1: "Upper limit"}}
safety.plot.profile(
    subject="01-701-1239",
    panels={"Value / upper limit": liver | scale},
    levels={"PARAMCD": {"ALT": "ALT", "Bilirubin": "BILI"}},
)
```

### `x_axis=` and `x_lines=`: the shared time axis

```python
safety.plot.profile(
    subject="01-701-1239",
    panels={"Dose (mg)": dose, "ALT (U/L)": alt | {"high": "ANRHI"}},
    x_axis={"min": 0, "max": 200, "ticks": "every 28", "label": "Day"},
    x_lines={15: "Higher dose", 169: "Lower dose"},
)
```

### `time_unit=` and `show_in=`: weeks instead of days

`time_unit` is the unit of your data, by default `"days"`, and `show_in` the unit of the axis.
Both can be `"days"`, `"weeks"`, `"months"` or `"years"`:

```python
safety.plot.profile(
    subject="01-701-1239",
    panels={"Dose (mg)": dose, "ALT (U/L)": alt | {"high": "ANRHI"}},
    time_unit="days",
    show_in="weeks",
)
```

### `colors=` and `levels=`: colors, order and names

The keys of `colors` are the values of the column in `"color"`, or the name of a panel without
`"color"`:

```python
safety.plot.profile(
    subject="01-701-1239",
    panels={
        "Dose (mg)": dose,
        "ALT (U/L)": alt,
        "Adverse events": events | {"color": "AESEV"},
    },
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    colors={
        "Dose (mg)": "#1b7f5a",
        "ALT (U/L)": "#7B3FA0",
        "Mild": "#cfe0f3",
        "Moderate": "#1d4e9e",
    },
)
```

### A list in `subject=`: one page for each subject

```python
safety.plot.profile(
    subject=["01-701-1239", "01-709-1102"],
    panels={"ALT (U/L)": alt | {"high": "ANRHI"}, "Adverse events": events},
)
```

[Shared parameters of all figures](index.md#shared-parameters)

### Errors

A panel requires the time:

```{.python .error}
safety.plot.profile(
    subject="01-701-1239", panels={"ALT (U/L)": {"data": adlb, "value": "AVAL"}}
)
```

The normal range requires `"value"`, so it does not apply to adverse events:

```{.python .error}
safety.plot.profile(
    subject="01-701-1239", panels={"Adverse events": events | {"high": 5}}
)
```
