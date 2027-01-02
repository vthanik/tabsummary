{{signature}}

## See also

| | |
|---|---|
| [`plot.waterfall`](waterfall.md) | One bar for each subject, sorted by height |
| [`plot.spider`](spider.md) | Change from baseline, one line for each subject |
| [`plot.timeline`](timeline.md) | Periods and events of one subject |
| [Change a figure](../figure.md) | Legend, axes, colors, texts and size: a method for each part |
| [Tumor response in oncology trials](../../guide/figures/cancer.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with one row for each subject. After [`ts.subject_data`](../subject_data.md), you can
    leave it out, for example `patients.plot.swimmer("TRTDURM")`.

`bars`
:   Length of the lanes. The longest is at the top, unless `sort` says otherwise.

    - A variable with a duration, for example `bars="TRTDURM"`, the months on treatment. Each lane starts
      at 0.
    - A dictionary, for several bars in a lane, such as doses. For example `bars={"data": doses,
      "start": "first_day", "end": "last_day", "color": "dose"}`.

    The keys of the dictionary:

    - `"end"`: variable with the end of the bar. Required.
    - `"start"`: variable with the start. Default: 0.
    - `"color"`: variable whose values set the color.
    - `"data"`: data frame with the bars. Default: `data`.
    - `"where"`: condition that selects rows, for example `{"AVALC": ["CR", "PR"]}`.
    - `"id"`: the subject variable of `"data"`, if it has another name there.

    If the start and the end are dates, the axis is a
    [calendar](../../guide/figures.md#dates-on-an-axis), and the bar includes its last day. A bar without
    a start or an end is not drawn, and a note counts it.

`color`
:   Color of the lanes. Default: the groups in `by`.

    - A variable of the subjects, for example `color="BOR"`, the best response.
    - A dictionary for a value in another data frame, for example `color={"data": adrs, "value":
      "AVALC"}`. It can also contain `"where"` and `"id"`.

    A subject can have only one value. Without a value, the lane is white. If `bars` is a dictionary, use
    its key `"color"` instead.

`inner_bars`
:   Thinner bars on the lanes, such as the time in response. Default: none.

    - A dictionary with the same keys as `bars`, for example `inner_bars={"data": adrs, "start":
      "STARTM", "end": "ENDM", "color": "AVALC"}`. A very short period, such as one day, is drawn a
      little longer, so that its color is visible. `.numbers` has its true length.
    - A variable with a duration, for example `inner_bars="LASTSCAN"`. The bar starts at 0.

`marks`
:   Events as symbols in the lanes. The key is the name in the legend, the value the variable with the
    time, for example `marks={"Death": "DTHMONTH"}`. For an event in another data frame, or for some rows
    only, the value is a [dictionary](#marks-day-an-event-on-its-day).

`ongoing`
:   Which subjects are still on treatment: a condition as in `where`, for example `ongoing={"EOTSTT":
    "ONGOING"}`. An arrow stands at the end of their lanes. Default: no arrows.

`columns`
:   Columns of text beside the lanes, after the id of the subject. Default: only the id.

    - One variable or a list, for example `columns=["AGE", "SEX"]`. The labels come from `labels`.
    - A dictionary with each variable and its label, for example `columns={"AGE": "Age"}`.

`sort`
:   `"alphabetical"`: the lanes in the order of the ids. Default: the longest lane at the top.

`sort_by`
:   Variable that sets the order of the lanes. Write it in place of `sort`, not beside it.

    - A variable of the subjects or of `data`, for example `sort_by="BOR"`, the best response. It needs one value
      for each subject. The responses are in their order CR, PR, SD, PD, and `levels` can set another one.
      Subjects with the same value stay in the default order. Subjects without a value are last, and a
      note counts them.
    - A list, for example `sort_by=["BOR", "BESTCHG"]`: by the first variable, and within its values by the next.

    For an order of your own, list the subjects in `levels`, for example `levels={"USUBJID": ["C-024",
    "C-010"]}`. Only these are then shown.

`ascending`
:   Direction of `sort` or `sort_by`. `True`, the default for a variable: the smallest value or the first category is at
    the top. `False`: the largest. With a list in `sort_by`, one for each variable, for example `ascending=[True,
    False]`. Without `sort` and `sort_by`, `ascending=True` puts the shortest lane at the top.

`per_page`
:   Number of lanes in each plot of a picture, for example `per_page=30`. The other subjects are in
    further pictures. Default: up to 20 lanes, divided evenly, so 30 subjects give two pictures of 15. With
    more than 50 lanes in a picture, the lanes are thin and have no text beside them.

`time_unit`
:   Unit of the time in the data: `"days"`, `"weeks"`, `"months"` or `"years"`. It stands in the label
    of the axis and sets suitable ticks, such as every 28 days. Default: only the label of the variable.

    With `"days"` and a `"start"`, a bar includes its last day: day 5 to day 7 are three days, drawn from
    4 to 7. [Where a day is drawn](timeline.md#time_unit-where-a-day-is-drawn).

`display_unit`
:   Unit to convert all times to, for example `time_unit="days", display_unit="months"`. Requires
    `time_unit`. A month has 30.4375 days, a year 365.25 days. Numbers in methods, such as
    `.add_refline(x=6)`, are then in the converted unit. For dates, neither is needed.

## Examples

The data come from a simulated cancer trial. `adsl` has one row for each subject, with the months on
treatment in `TRTDURM`. `adrs` contains the start and the end of each response, and `adtr` one row for
each scan. The first examples show 11 subjects: 65 years or older, stage III, on the new drug.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adrs = pd.read_csv("data/cancer_adrs.csv")
adtr = pd.read_csv("data/cancer_adtr.csv")
patients = ts.subject_data(
    adsl,
    id="USUBJID",
    where={"STAGE": "III", "AGE": ">=65", "TRT01P": "New drug"},
    labels={
        "USUBJID": "Patient",
        "TRTDURM": "Months on treatment",
        "BOR": "Best response",
    },
)
```

### `bars=`: a lane for each subject

Name the variable with the time on treatment:

```python
patients.plot.swimmer(bars="TRTDURM")
```

`bars` is the second parameter, so its name can be left out, as in the next examples.

Without `ts.subject_data`, set `id` to the variable that identifies the subject:

```python
people = pd.DataFrame(
    {
        "patient": ["Ann", "Bea", "Cleo", "Dina"],
        "weeks": [31, 12, 24, 40],
        "relapse": [18, None, 20, None],
    }
)
ts.plot.swimmer(people, "weeks", id="patient", time_unit="weeks")
```

### `marks=`: events in the lanes

For each event, write its name and the variable with its time. If the time is empty, the event did not
occur:

```python
patients.plot.swimmer("TRTDURM", marks={"Death": "DTHMONTH"})
```

### `ongoing=`: who is still on treatment

`ongoing` is a condition. The lanes of these subjects end with an arrow:

```python
lanes = patients.plot.swimmer(
    "TRTDURM",
    color="BOR",
    marks={"Death": "DTHMONTH"},
    ongoing={"EOTSTT": "ONGOING"},
)
lanes
```

The legend gives the number of subjects with each event.

### `marks=`, `"day"`: an event on its day

For an event in another data frame, the value is a dictionary. `"data"` is the data frame, and `"day"`
its variable with the time, in the unit of `bars`:

```python
patients.plot.swimmer(
    "TRTDURM", marks={"Response starts": {"data": adrs, "day": "STARTM"}}
)
```

| Key in `marks` | Description | Default |
|---|---|---|
| `"data"` | Data frame with the event | The data frame of the subjects |
| `"day"` | Variable with the time | The end of the lane |
| `"where"` | Rows to use | All rows |
| `"keep"` | `"first"` or `"last"` event of each subject | All events |
| `"split"` | Variable whose values have their own symbols | One symbol |
| `"text"` | Variable with a text beside the symbol | No text |
| `"id"` | Subject variable, if it has another name in `"data"` | The value of `id` |

Events of the same day stand above each other. Each symbol keeps its place on the axis.

### `marks=`, `"split"`: a symbol for each value

Complete and partial responses with their own symbols:

```python
patients.plot.swimmer(
    "TRTDURM",
    marks={"Response": {"data": adrs, "day": "STARTM", "split": "AVALC"}},
)
```

### `marks=`, `"where"` and `"keep"`: some of the events

`adtr` has a scan every two months. These are the first and the last scan of each subject with a decrease
of the tumor size of at least 30%:

```python
smaller = {"data": adtr, "day": "MONTH", "where": {"PCHG": "<=-30"}}
scans = patients.plot.swimmer(
    "TRTDURM",
    marks={
        "First": {**smaller, "keep": "first"},
        "Last": {**smaller, "keep": "last"},
    },
)
scans
```

### `marks=`, `"text"`: a text beside the symbol

Side effects with their names. Texts without room are not shown, and a note counts them:

```python
effects = pd.DataFrame(
    {
        "patient": ["Ann", "Ann", "Cleo", "Dina"],
        "week": [4, 16, 9, 22],
        "term": ["Rash", "Headache", "Nausea", "Fatigue"],
    }
)
ts.plot.swimmer(
    people,
    "weeks",
    id="patient",
    marks={"Side effect": {"data": effects, "day": "week", "text": "term"}},
)
```

### `color=`: a color for each lane

`color` is a variable of the subjects, here the sex. Without it, the colors show the groups of `by`:

```python
patients.plot.swimmer("TRTDURM", color="SEX", labels={"SEX": "Sex"})
```

The variable can be in another data frame. A subject without a row there has a white lane:

```python
patients.plot.swimmer("TRTDURM", color={"data": adrs, "value": "AVALC"})
```

### `levels=`: order, names and combined values

```python
patients.plot.swimmer(
    "TRTDURM",
    color="BOR",
    levels={"BOR": {"Response": ["CR", "PR"], "Stable": "SD", "Worse": "PD"}},
)
```

### `sort=` and `sort_by=`: the order of the lanes

The best response first, and within each response the longest treatment first:

```python
patients.plot.swimmer("TRTDURM", color="BOR", sort_by="BOR")
```

`sort="alphabetical"` puts the lanes in the order of the ids:

```python
patients.plot.swimmer("TRTDURM", color="BOR", sort="alphabetical")
```

### `ascending=`: turn the order around

`ascending=True` puts the smallest first, here the shortest lane:

```python
patients.plot.swimmer("TRTDURM", ascending=True)
```

With a list in `sort`, write one value for each variable. The worst response is first here, and within each
response the longest treatment:

```python
patients.plot.swimmer(
    "TRTDURM", color="BOR", sort_by=["BOR", "TRTDURM"], ascending=[False, False]
)
```

### `levels=` with ids: choose the subjects

List the subjects in the order that you want. A note counts the others:

```python
patients.plot.swimmer("TRTDURM", levels={"USUBJID": ["C-024", "C-010", "C-094"]})
```

### `columns=`: text beside the lanes

The id comes first, then the variables that you name. A dictionary sets the labels:

```python
table = patients.plot.swimmer(
    "TRTDURM", columns={"AGE": "Age", "SEX": "Sex", "TRTDURM": "Months"}
)
table
```

[`text_columns`](../figure/legend-and-texts.md#text_columns) moves a column to the right of the lanes:

```python
table.text_columns("TRTDURM", loc="right")
```

### `bars=` with a start and an end: several bars in a lane

The doses of four patients, in days. `"color"` is a variable of the same data frame:

```python
doses = pd.DataFrame(
    {
        "patient": ["P-1", "P-1", "P-1", "P-2", "P-2", "P-3", "P-4", "P-4"],
        "first_day": [1, 57, 85, 1, 29, 1, 1, 64],
        "last_day": [56, 84, 168, 28, 112, 98, 56, 91],
        "dose": [200, 100, 200, 200, 100, 200, 200, 150],
    }
)
ts.plot.swimmer(
    doses,
    bars={"start": "first_day", "end": "last_day", "color": "dose"},
    id="patient",
    labels={"patient": "Patient", "dose": "Dose (mg)"},
    time_unit="days",
)
```

The lane that ends last is at the top. A gap does not make a lane shorter.

If the bars are in another data frame, add `"data"`. `"where"` selects its rows, and `"id"` is its
subject variable. Here, only the time in response is drawn. A note counts the subjects without a
response:

```python
other = adrs.rename(columns={"USUBJID": "patient_no"})
patients.plot.swimmer(
    bars={
        "data": other,
        "id": "patient_no",
        "start": "STARTM",
        "end": "ENDM",
        "color": "AVALC",
    },
    time_unit="months",
)
```

### `bars=` with dates: when each patient was treated

If the start and the end are dates, the times in `marks` are dates too. The longest time from the first
start to the last end is at the top:

```python
treated = pd.DataFrame(
    {
        "patient": ["P-1", "P-2", "P-3", "P-4"],
        "first": pd.to_datetime(
            ["2023-10-02", "2023-11-20", "2024-01-15", "2024-02-05"]
        ),
        "last": pd.to_datetime(
            ["2024-03-17", "2024-03-10", "2024-04-21", "2024-05-05"]
        ),
        "response": pd.to_datetime(["2023-12-01", None, "2024-03-11", None]),
    }
)
calendar = ts.plot.swimmer(
    treated,
    bars={"start": "first", "end": "last"},
    id="patient",
    marks={"Response": "response"},
    labels={"patient": "Patient"},
)
calendar.add_refline(x="2024-02-01", label="Protocol amendment")
```

### `inner_bars=`: thinner bars on the lanes

The lane is the time on treatment. The thin bar is the time in response:

```python
patients.plot.swimmer(
    "TRTDURM",
    inner_bars={"data": adrs, "start": "STARTM", "end": "ENDM", "color": "AVALC"},
)
```

A variable is possible too. The thin bar then starts at 0. `labels` sets its name in the legend:

```python
last = adtr.groupby("USUBJID", as_index=False).agg(LASTSCAN=("MONTH", "max"))
followed = ts.subject_data(
    adsl.merge(last),
    id="USUBJID",
    where={"STAGE": "IV", "AGE": "<45"},
    labels={"USUBJID": "Patient", "TRTDURM": "Months"},
)
followed.plot.swimmer(
    "TRTDURM", inner_bars="LASTSCAN", labels={"LASTSCAN": "Until the last scan"}
)
```

### `panels=`: a plot for each group

```python
older = ts.subject_data(
    adsl,
    id="USUBJID",
    where={"AGE": ">=75"},
    labels={"USUBJID": "Patient", "TRTDURM": "Months"},
)
older.plot.swimmer("TRTDURM", panels="TRT01P")
```

### `per_page=`: many subjects

With `per_page=8`, each plot has 8 lanes, and the subjects that are left are in the next picture:

```python
many = older.plot.swimmer(
    "TRTDURM", panels="TRT01P", per_page=8, ongoing={"EOTSTT": "ONGOING"}
)
many
```

One PDF holds all pictures, `many.save("swimmer.pdf")`. For a file each, write `{page}`, the number of the
picture:

```python
many.save("swimmer-{page}.png")
```

In a report for PDF, Word, RTF or Excel, each picture has its own page, with the same titles:

```python
import tabreport as tr

(
    tr.Report(many)
    .title("Figure 14.2", "Time on treatment")
    .save("swimmer.pdf", "swimmer.docx", "swimmer.rtf", "swimmer.xlsx")
)
```

All subjects of the trial in one picture. Above 50 lanes, the ids have no room, and a note says so:

```python
trial = ts.subject_data(adsl, id="USUBJID", by="TRT01P")
trial.plot.swimmer("TRTDURM", per_page=160, marks={"Death": "DTHMONTH"})
```

### `time_unit=` and `display_unit=`: another unit of time

`time_unit` is the unit in the data, and `display_unit` the one in the figure. All times are converted, also
those in `marks`:

```python
patients.plot.swimmer(
    "TRTDURM",
    time_unit="months",
    display_unit="weeks",
    marks={"Death": "DTHMONTH"},
    labels={"TRTDURM": "Time on treatment"},
)
```

### Colors and symbols

[`group`](../figure/legend-and-texts.md#group) changes a value of `color` and
[`marks`](../figure/lines-symbols-and-areas.md#marks) an event:

```python
(
    lanes.group("PR", color="skyblue")
    .group("PD", color="lightgray")
    .marks(group="Death", marker="square", color="black")
)
```

An open symbol for the last scan:

```python
scans.marks(group="Last", marker="open circle")
```

### The axis of time

A tick every three months, and a line at one year:

```python
lanes.x_axis(label="Months since the first dose", ticks="every 3").add_refline(
    x=12, label="One year"
)
```

A part of the time. An arrow shows where a lane goes on, and a note counts the symbols outside:

```python
lanes.x_axis(limits=(0, 9))
```

### Get the numbers

`.numbers` has a row for each bar, arrow and symbol, and `.results` the number of subjects with each:

```python
lanes.results
```

### Errors

With a dictionary in `bars`, the color belongs inside it:

```{.python .error}
patients.plot.swimmer(
    bars={"data": adrs, "start": "STARTM", "end": "ENDM"}, color="AVALC"
)
```

An unknown key in `marks`:

```{.python .error}
patients.plot.swimmer(
    "TRTDURM", marks={"Response": {"data": adrs, "month": "STARTM"}}
)
```

Two orders for the same lanes:

```{.python .error}
patients.plot.swimmer(
    "TRTDURM", sort_by="AGE", levels={"USUBJID": ["C-024", "C-010", "C-094"]}
)
```

A bar with dates requires its start:

```{.python .error}
ts.plot.swimmer(treated, bars="last", id="patient")
```
