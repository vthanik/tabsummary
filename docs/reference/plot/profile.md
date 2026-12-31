{{signature}}

## See also

| | |
|---|---|
| [`plot.timeline`](timeline.md) | Events of one subject over time |
| [`plot.lines`](lines.md) | One line for each subject |
| [`plot.hys_law`](hys_law.md) | ALT or AST against bilirubin, to detect liver injury |
| [Change a figure](../figure.md) | Legend, axes, colors, texts and size: a method for each part |
| [Individual patients](../../guide/figures/one-subject.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with the subjects, or the one that the panels use. After
    [`ts.subject_data`](../subject_data.md), you can leave it out and name a data frame in each
    panel.

`subject`
:   Id of the subject, as in the data, for example `subject="01-701-1239"`. The id and the group stand
    above the panels.

    - A list of ids, for example `["01-701-1239", "01-709-1102"]`, makes a picture for each subject.
    - You can leave it out only if the data contain a single subject.

`panels`
:   Panels of the figure, from top to bottom. The key is the heading, the value a dictionary with
    the columns, for example `panels={"ALT (U/L)": {"data": adlb, "value": "AVAL", "day": "ADY"}}`.
    Here, `AVAL` is the column with the measured value, and `ADY` the one with the day. In other
    figures, `panels` is a single column.

    The columns determine what is drawn:

    | Columns | What is drawn | For |
    |---|---|---|
    | `"value"`, `"day"` | A line with a symbol at each value | Laboratory values, weight |
    | `"start"`, `"end"` | A bar in a row for each name | Adverse events, medicines |
    | `"start"`, `"end"`, `"value"` | Bars as high as the value | Doses |
    | `"day"` | A symbol on each day | Visits, response at a scan |

    Optional keys:

    - `"data"`: data frame of the panel. Default: `data`.
    - `"where"`: condition that selects rows, for example `{"PARAMCD": "ALT"}`.
    - `"id"`: the subject column of `"data"`, if it has another name there.
    - `"text"`: column with the names of the bars, or with a text beside each symbol. Not for doses.
    - `"color"`: column whose values set the color. In a panel with lines, each value has its own
      line. In a panel with symbols, each value has its own row.
    - `"low"` and `"high"`: limits of the normal range, each a column or a number. Only in a panel with
      `"value"` and `"day"`. Values above or below are drawn as triangles.

    A row without a day or a value is not drawn, and a note counts it. The same bar in several rows of
    the data is drawn once.

`time_unit`
:   Unit of the time in the data: `"days"`, `"weeks"`, `"months"` or `"years"`. With days, a bar
    includes its last day, and there is no day 0. `None` leaves the times as they are and labels the
    axis `Time`. [Where a day is drawn](timeline.md#time_unit-where-a-day-is-drawn).

`show_in`
:   Unit to convert the times to, for example `time_unit="days", show_in="months"`. Requires
    `time_unit`. A month has 30.4375 days, a year 365.25 days. All panels share this axis. Numbers
    in methods, such as `.add_refline(x=6)`, are then in the converted unit.

`start`
:   Where the time axis begins, in the unit of the axis, for example `start=-30`. Default: 0, or the
    first value if it is earlier. A bar that ended before is not drawn, and a note counts it.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, `adlb` one row for
each laboratory value, and `adae` one row for each adverse event. The days are counted from the
first dose.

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
    labels={"AESEV": "Severity"},
)
```

### `subject=` and `panels=`: values and events over time

Name the subject, and for each panel its heading and its columns. `"value"` and `"day"` draw a line,
`"start"` and `"end"` draw bars, and `"text"` names the bars:

```python
alt = {"data": adlb, "where": {"PARAMCD": "ALT"}, "value": "AVAL", "day": "ADY"}
events = {"data": adae, "start": "ASTDY", "end": "AENDY", "text": "AEDECOD"}
safety.plot.profile(
    subject="01-701-1239", panels={"ALT (U/L)": alt, "Adverse events": events}
)
```

An arrow means that no end is recorded. A note below the figure says so.

Without `ts.subject_data`, set `id` to the column that identifies the subject. If the values are
in the same data frame, leave out `"data"`:

```python
visits = pd.DataFrame(
    {
        "patient": [7, 7, 7, 7, 7],
        "day": [1, 8, 15, 29, 57],
        "weight": [81.2, 80.6, 79.1, 77.9, 78.4],
        "pain": [6, 5, 5, 3, 2],
    }
)
ts.plot.profile(
    visits,
    7,
    id="patient",
    panels={
        "Weight (kg)": {"value": "weight", "day": "day"},
        "Pain (0 to 10)": {"value": "pain", "day": "day"},
    },
)
```

### `"low"` and `"high"`: the normal range

Each limit is a column or a number. The normal range is shaded, and values outside have another
symbol. The limits can change from visit to visit:

```python
lab = {"data": adlb, "value": "AVAL", "day": "ADY", "high": "ANRHI"}
safety.plot.profile(
    subject="01-701-1239",
    panels={
        "ALT (U/L)": {**lab, "where": {"PARAMCD": "ALT"}},
        "Bilirubin (umol/L)": {**lab, "where": {"PARAMCD": "BILI"}},
        "Potassium (mmol/L)": {
            **lab,
            "where": {"PARAMCD": "K"},
            "low": 3.5,
            "high": 5,
        },
    },
)
```

### `"color"`: a color for each value of a column

For bars, for example by severity. `levels` sets the order and the names:

```python
safety.plot.profile(
    subject="01-714-1195",
    panels={"Adverse events": {**events, "color": "AESEV"}},
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
)
```

For lines, each value has its own line. Here, two tests share a panel, because each value is divided
by its upper limit of normal:

```python
adlb["TIMES"] = adlb["AVAL"] / adlb["ANRHI"]
liver = {
    "data": adlb,
    "where": {"PARAMCD": ["ALT", "BILI"]},
    "value": "TIMES",
    "day": "ADY",
    "color": "PARAMCD",
}
names = {"PARAMCD": {"ALT": "ALT", "Bilirubin": "BILI"}}
safety.plot.profile(
    subject="01-701-1239", panels={"Value / upper limit": liver}, levels=names
)
```

### `"value"` with `"start"` and `"end"`: doses

These bars are as high as the value. In this simulated cancer trial, each cycle has 21 days. This
patient received no dose in cycle 6, and a lower one from cycle 8:

```python
adex = pd.read_csv("data/cancer_adex.csv")
adex["FIRST"] = 21 * (adex["CYCLE"] - 1) + 1
adex["LAST"] = 21 * adex["CYCLE"]
dose = {"data": adex, "start": "FIRST", "end": "LAST", "value": "DOSE"}
cancer = pd.read_csv("data/cancer_adsl.csv")
trial = ts.subject_data(cancer, id="USUBJID", by="TRT01P")
trial.plot.profile(subject="C-074", panels={"Dose (mg)": dose})
```

### `"day"` alone: events of one day

A symbol on each day, here for each blood test:

```python
tests = {"data": adlb, "day": "ADY"}
safety.plot.profile(
    subject="01-709-1102", panels={"Blood tests": tests, "Adverse events": events}
)
```

With `"color"`, each value has its own row, here the response at each scan:

```python
scans = pd.DataFrame(
    {
        "USUBJID": "C-074",
        "DAY": [62, 123, 184, 244, 305],
        "RESPONSE": ["SD", "PR", "PR", "PR", "PD"],
    }
)
response = {"data": scans, "day": "DAY", "color": "RESPONSE"}
trial.plot.profile(
    subject="C-074", panels={"Dose (mg)": dose, "Response": response}
)
```

### `"text"`: the values beside the symbols

It names a column, here the one that is drawn. Texts without room are not shown, and a note counts
them:

```python
safety.plot.profile(
    subject="01-701-1239",
    panels={"ALT (U/L)": {**alt, "high": "ANRHI", "text": "AVAL"}},
)
```

### Everything of one patient

Dose, tumor size, response and adverse events of one patient. The size of the tumor is measured in
months, so it is first converted to days:

```python
adtr = pd.read_csv("data/cancer_adtr.csv")
adtr["DAY"] = adtr["MONTH"] * 30.4375 + 1
effects = {
    "data": pd.read_csv("data/cancer_adae.csv"),
    "start": "ASTDY",
    "end": "AENDY",
    "text": "AEDECOD",
    "color": "AETOXGR",
}
patient = trial.plot.profile(
    subject="C-074",
    panels={
        "Dose (mg)": dose,
        "Tumor size, change (%)": {"data": adtr, "value": "PCHG", "day": "DAY"},
        "Response": response,
        "Adverse events": effects,
    },
    labels={"AETOXGR": "Grade"},
)
patient
```

### Lines, colors and axes of one panel

A method with `panel=` changes one panel. The panels have different units, so `y_axis` and a line at a
value of `y` need it:

```python
(
    patient.y_axis(panel="Tumor size, change (%)", limits=(-90, 30), ticks="every 30")
    .add_refline(y=-30, label="Partial response", panel="Tumor size, change (%)")
    .bars(panel="Dose (mg)", color="#CFE0F3")
    .lines(panel="Tumor size, change (%)", color="#7B3FA0")
    .points(panel="Tumor size, change (%)", color="#7B3FA0")
)
```

A line at a day goes through all panels:

```python
patient.x_axis(label="Day", ticks="every 42").add_refline(x=62, label="First scan")
```

A log axis for values that rise to many times the normal value:

```python
enzymes = pd.DataFrame(
    {
        "id": 1,
        "day": [1, 8, 15, 22, 29, 43, 57],
        "alt": [24, 31, 410, 1260, 380, 72, 33],
    }
)
rise = ts.plot.profile(
    enzymes,
    1,
    id="id",
    panels={"ALT (U/L)": {"value": "alt", "day": "day", "high": 40}},
)
rise.y_axis(scale="log").add_refline(x=16, label="Drug stopped")
```

A color of your own for each severity:

```python
severity = safety.plot.profile(
    subject="01-714-1195", panels={"Adverse events": {**events, "color": "AESEV"}}
)
severity.group("SEVERE", color="firebrick").group("MODERATE", color="orange")
```

### A list in `subject=`: a picture for each subject

```python
two = safety.plot.profile(
    subject=["01-714-1195", "01-709-1102"],
    panels={"ALT (U/L)": {**alt, "high": "ANRHI"}, "Adverse events": events},
)
two
```

Every method changes all pictures. Put the name of the id column in braces, and `.save()` writes a file for
each subject, such as `profile-01-714-1195.png`:

```python
two.title("Study 101").save("profile-{USUBJID}.png")
```

One report with a page for each subject:

```python
import tabreport as tr

pages = []
for subject in ["01-714-1195", "01-709-1102"]:
    plot = safety.plot.profile(
        subject=subject, panels={"ALT (U/L)": alt, "Adverse events": events}
    )
    pages.append(tr.figure(plot).title("Listing 16.2", f"Patient {subject}"))
tr.save(pages, "profiles.pdf")
```

### `time_unit=` and `show_in=`: weeks instead of days

`time_unit` is the unit of your data, by default `"days"`, and `show_in` the unit of the axis:

```python
safety.plot.profile(
    subject="01-701-1239",
    panels={"ALT (U/L)": {**alt, "high": "ANRHI"}, "Adverse events": events},
    time_unit="days",
    show_in="weeks",
)
```

### `start=`: where the time axis begins

This patient had a headache before the first dose. The axis begins at 0, so the headache is not drawn,
and a note counts it:

```python
early = pd.DataFrame(
    {
        "patient": 3,
        "what": ["Headache", "Nausea", "Rash"],
        "from": [-20, 4, 12],
        "to": [-11, 9, None],
    }
)
symptoms = {"Symptoms": {"start": "from", "end": "to", "text": "what"}}
ts.plot.profile(early, 3, id="patient", panels=symptoms)
```

With `start`, you see it:

```python
ts.plot.profile(early, 3, id="patient", panels=symptoms, start=-28)
```

### From dates to days

The time axis shows days since the start, so calculate the days first. The day of the first dose is
day 1:

```python
weights = pd.DataFrame(
    {
        "patient": 12,
        "visit": pd.to_datetime(["2024-03-04", "2024-03-18", "2024-04-02"]),
        "weight": [64.0, 63.1, 63.8],
    }
)
first_dose = pd.Timestamp("2024-03-04")
weights["day"] = (weights["visit"] - first_dose).dt.days + 1
ts.plot.profile(
    weights,
    12,
    id="patient",
    panels={"Weight (kg)": {"value": "weight", "day": "day"}},
)
```

### Get the numbers

`.numbers` has a row for each symbol and bar. The column `range` says if a value lies above or below the
normal range:

```python
ranges = safety.plot.profile(
    subject="01-701-1239", panels={"ALT (U/L)": {**alt, "high": "ANRHI"}}
)
ranges.numbers[["start", "value", "high", "range"]]
```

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
    subject="01-701-1239", panels={"Adverse events": {**events, "high": 5}}
)
```

Dates have no place on this axis:

```{.python .error}
ts.plot.profile(
    weights,
    12,
    id="patient",
    panels={"Weight (kg)": {"value": "weight", "day": "visit"}},
)
```
