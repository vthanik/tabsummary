{{signature}}

## See also

| | |
|---|---|
| [`plot.timeline`](timeline.md) | One patient, only what lasted some time |
| [`plot.lines`](lines.md) | The values of many patients, one line for each |
| [`plot.hys_law`](hys_law.md) | Is there a sign of liver injury in the whole study? |
| [One patient](../../guide/figures/one-subject.md) | The guide to these figures |

## Parameters

`data`
:   The table with the patients, or the table that the panels use. After `ts.subject_data` you can
    leave it out, and name the tables in `panels=`.

`subject`
:   Which patient to show.

    - One id: `subject="01-701-1239"`.
    - A list, `subject=["01-701-1239", "01-709-1102"]`: one page for each patient.

    Write the id as it is in your data. The group of the patient stands beside it in the heading.
    You can leave `subject=` out only if there is one patient in the data.

`panels`
:   The parts of the figure, from top to bottom. Write a name, then a dictionary with the columns:
    `panels={"ALT (U/L)": {"data": adlb, "value": "AVAL", "day": "ADY"}}`. The name stands above the
    part.

    The columns that you name decide what is drawn:

    - `"value"` and `"day"`: a line with points, for a laboratory value.
    - `"value"`, `"start"` and `"end"`: bars that are as high as the value, for doses.
    - `"start"` and `"end"`: bars in lines, for adverse events. `"text"` is the column with the name
      above each bar.
    - `"day"` alone: a symbol on each day, for visits or a response.

    Words for all kinds:

    - `"data"`: the table, if it is another one than `data`.
    - `"where"`: which of its rows, `{"PARAMCD": "ALT"}`.
    - `"id"`: the column with the patient, if this table calls it something else.
    - `"color"`: a column. Each of its values gets a color. In a part with lines, each value gets
      its own line.

    Words for a part with a value:

    - `"low"` and `"high"`: the ends of the normal range, only together with `"day"`. Each is a
      column or a number. A value above gets a triangle up, a value below a triangle down.
    - `"y_axis"` and `"y_lines"`: the axis of this part, written as
      [for all figures](index.md#words-of-all-figures). They stand here because each part has its
      own axis.

    An empty end of a bar gives an arrow to the right. A row without a day or a value is not drawn,
    and a note counts it. This `panels=` is not the one of the other figures, where it names one
    column.

`time_unit`
:   The unit of the time in your data: `"days"`, `"weeks"`, `"months"` or `"years"`. If you leave it
    out: `"days"`.

    With days, a bar goes from the start of its first day to the end of its last day. Day 1 is the
    first day, and there is no day 0. `None` changes nothing and calls the axis "Time".

`show_in`
:   The unit that the reader sees, if it is another one: `show_in="weeks"`. It takes the same four
    words. A month has 30.4375 days and a year 365.25 days. All parts share this axis.

    Numbers in `x_axis=` and `x_lines=` are in the unit that the reader sees.

## Examples

The data are from a public CDISC study. `adsl` has one row for each patient, `adlb` one row for each
laboratory value, and `adae` one row for each adverse event. The days count from the first dose. The
patient of the examples had a high ALT, a liver value, and a high bilirubin.

```python
import pandas as pd
import tabular_summary as ts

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

Each panel has a name and says which columns to use. `"value"` and `"day"` together give a line with
points:

```python
alt = {"data": adlb, "where": {"PARAMCD": "ALT"}, "value": "AVAL", "day": "ADY"}
safety.plot.profile("01-701-1239", panels={"ALT (U/L)": alt})
```

Without `ts.subject_data`, name the column with the patient. If the values are in the same table,
leave `"data"` out:

```python
ts.plot.profile(
    adlb,
    "01-701-1239",
    id="USUBJID",
    panels={"ALT (U/L)": {"where": {"PARAMCD": "ALT"}, "value": "AVAL", "day": "ADY"}},
)
```

### `"low"` and `"high"`: the normal range

Each of them is a column or a number. The normal range is shaded, and a value beyond it gets another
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

### `"start"` and `"end"`: events that lasted some time

They give bars, and `"text"` is the name above each. An arrow says that no end is recorded:

```python
events = {"data": adae, "start": "ASTDY", "end": "AENDY", "text": "AEDECOD"}
safety.plot.profile(
    subject="01-701-1239",
    panels={"ALT (U/L)": alt | {"high": "ANRHI"}, "Adverse events": events},
)
```

### `"value"` with `"start"` and `"end"`: doses

They give bars that are as high as the value. The study data have no doses, so these are made up.
`"id"` names the patient in a table that calls it something else:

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

### `"day"` alone: something that happened on one day

It gives a symbol on each day:

```python
visits = {"data": adlb, "day": "ADY"}
safety.plot.profile(
    subject="01-701-1239", panels={"Blood tests": visits, "ALT (U/L)": alt}
)
```

### `"color"`: a color for each value of a column

It works in every kind of panel. Bars:

```python
safety.plot.profile(
    subject="01-701-1239", panels={"Adverse events": events | {"color": "AESEV"}}
)
```

Symbols:

```python
result = {"data": adlb, "where": {"PARAMCD": "ALT"}, "day": "ADY", "color": "ANRIND"}
safety.plot.profile(
    subject="01-701-1239", panels={"ALT result": result, "ALT (U/L)": alt}
)
```

Lines. Here two tests share one axis, because each value is divided by the upper end of its normal
range:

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

These two words belong inside the panel:

```python
scale = {"y_axis": {"min": 0, "max": 3}, "y_lines": {1: "Upper limit"}}
safety.plot.profile(
    subject="01-701-1239",
    panels={"Value / upper limit": liver | scale},
    levels={"PARAMCD": {"ALT": "ALT", "Bilirubin": "BILI"}},
)
```

### `x_axis=` and `x_lines=`: the days, for all panels

```python
safety.plot.profile(
    subject="01-701-1239",
    panels={"Dose (mg)": dose, "ALT (U/L)": alt | {"high": "ANRHI"}},
    x_axis={"min": 0, "max": 200, "ticks": "every 28", "label": "Day"},
    x_lines={15: "Higher dose", 169: "Lower dose"},
)
```

### `time_unit=` and `show_in=`: weeks instead of days

`time_unit=` is the unit of your data, and `"days"` if you leave it out. `show_in=` is the unit that
you want to see. Both can be `"days"`, `"weeks"`, `"months"` or `"years"`:

```python
safety.plot.profile(
    subject="01-701-1239",
    panels={"Dose (mg)": dose, "ALT (U/L)": alt | {"high": "ANRHI"}},
    time_unit="days",
    show_in="weeks",
)
```

### `colors=` and `levels=`: your own colors, order and names

`colors=` takes the name of a value, or the name of a panel without `"color"`:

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

### A list in `subject=`: one page for each patient

```python
safety.plot.profile(
    subject=["01-701-1239", "01-709-1102"],
    panels={"ALT (U/L)": alt | {"high": "ANRHI"}, "Adverse events": events},
)
```

[All words that figures share](index.md#words-of-all-figures)

### When something is wrong

A panel must say when something happened:

```{.python .error}
safety.plot.profile(
    subject="01-701-1239", panels={"ALT (U/L)": {"data": adlb, "value": "AVAL"}}
)
```

A normal range belongs to a value, so it has no meaning for the adverse events:

```{.python .error}
safety.plot.profile(
    subject="01-701-1239", panels={"Adverse events": events | {"high": 5}}
)
```
