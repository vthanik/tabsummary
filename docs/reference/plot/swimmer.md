{{signature}}

## See also

| | |
|---|---|
| [`plot.waterfall`](waterfall.md) | One bar for each subject, sorted by height |
| [`plot.spider`](spider.md) | Change from baseline, one line for each subject |
| [`plot.timeline`](timeline.md) | Events of one subject over time |
| [Tumor response in oncology trials](../../guide/figures/cancer.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject. After `ts.subject_data`, you can leave it out, for
    example `patients.plot.swimmer("TRTDURM")`.

`bars`
:   Length of the lanes. The longest is at the top. For bars with a start and an end, see the
    [order of the lanes](#bars-with-a-start-and-an-end-several-bars-in-one-lane).

    - A column with a duration, for example `bars="TRTDURM"`. Each subject has one bar, which starts
      at 0.
    - A dictionary, for several bars in a lane, such as the doses. For example `bars={"data": doses,
      "start": "first_day", "end": "last_day", "color": "dose"}`.

    The keys of the dictionary:

    - `"end"`: column with the end of the bar. Required.
    - `"start"`: column with the start. Default: 0.
    - `"color"`: column whose values set the color.
    - `"data"`: data frame with the bars. Default: `data`.
    - `"where"`: condition that selects rows, for example `{"AVALC": ["CR", "PR"]}`.
    - `"id"`: the subject column of `"data"`, if it has another name there.

    A bar without a start or an end is not drawn, and a note counts it.

    If the start and the end are dates, the axis is a
    [calendar](../../guide/figures.md#dates-on-an-axis). Both are then required, and the bar includes its
    last day. `inner_bars` and the days in `marks` must be dates too.

`color`
:   Color of the lanes, if `bars` is a column. Default: the groups in `by`.

    - A column of the subjects, for example `color="BOR"`, the best response.
    - A dictionary for a value in another data frame, for example `color={"data": adrs, "value":
      "AVALC"}`. It can also contain `"where"` to select rows, and `"id"` if the subject column has
      another name there.

    A subject can have only one value. Without a value, the lane is white. If `bars` is a
    dictionary, use its key `"color"` instead.

`inner_bars`
:   Thinner bars inside the lanes, such as the time in response, in the same unit of time as `bars`.

    - A column with a duration, for example `inner_bars="LASTSCAN"`. The bar starts at 0.
    - A dictionary with the same keys as `bars`, for example `inner_bars={"data": adrs, "start":
      "STARTM", "end": "ENDM", "color": "AVALC"}`.

    Without `"color"`, the bars are dark, and the legend shows the label of the column with the end.

`end_text`
:   Column whose text is printed at the end of each lane, for example `end_text="BOR"`. Default: no text.

`left_columns`
:   Columns printed at the left of the lanes. Default: the id of the subject.

    - `False`: no columns.
    - One column, or a list of columns, for example `["USUBJID", "BOR"]`. The headings are the labels of
      the columns.
    - A dictionary with each column and its heading, for example `{"USUBJID": "Patient", "AGE":
      "Age"}`.

`time_unit`
:   Unit of the time in the data: `"days"`, `"weeks"`, `"months"` or `"years"`. It labels the axis
    and sets suitable ticks, such as 28 days or 12 weeks. Default: the axis shows the label of the
    column in `bars`, or `Time`.

    With `"days"` and a `"start"`, a bar includes its last day: day 5 to day 7 are three days, drawn from
    4 to 7. [Where a day is drawn](timeline.md#time_unit-where-a-day-is-drawn).

`show_in`
:   Unit to convert the times to, for example `time_unit="days", show_in="months"`. Requires
    `time_unit`. A month has 30.4375 days, a year 365.25 days. It also converts `inner_bars` and
    `marks`. Numbers in `x_axis` and `x_lines` are in the converted unit.

    `time_unit` and `show_in` are not for dates.

## Examples

The data come from a simulated cancer trial. `adsl` has one row for each subject, with the
months on treatment in `TRTDURM`. `adrs` contains the start and the end of each response, and
`adtr` one row for each scan. The examples show a subset of 11 subjects: 65 years or older,
stage III, on the new drug.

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
    labels={"USUBJID": "Patient", "TRTDURM": "Months", "BOR": "Best response"},
)
```

### `bars=`: one lane for each subject

The longest lane is at the top:

```python
patients.plot.swimmer("TRTDURM")
```

Without `ts.subject_data`, set `id` to the column that identifies the subject:

```python
ts.plot.swimmer(
    adsl,
    "TRTDURM",
    id="USUBJID",
    where={"STAGE": "III", "AGE": ">=65", "TRT01P": "New drug"},
)
```

### `color=`: a color for each lane

`color` is a column of the subjects. Without it, the colors show the groups of `by`:

```python
patients.plot.swimmer("TRTDURM", color="BOR")
```

The column can be in another data frame. A subject without a row there has a white lane:

```python
patients.plot.swimmer(
    "TRTDURM",
    color={"data": adrs, "value": "AVALC"},
)
```

### `marks=`, `"day"`: an event on its day

The key of the dictionary is the name in the legend, with the number of subjects. `"day"` is the
column with the time. If it is empty, the event did not occur. `"where"` selects the rows.
Without `"day"`, the mark is placed at the end of the lane:

```python
patients.plot.swimmer(
    "TRTDURM",
    color="BOR",
    marks={
        "Death": {"day": "DTHMONTH", "symbol": "square", "color": "black"},
        "Treatment ongoing": {"where": {"EOTSTT": "ONGOING"}, "symbol": "arrow"},
    },
)
```

| Key in `marks` | Description | Default |
|---|---|---|
| `"data"` | Data frame with the event | The data frame of the subjects |
| `"day"` | Column with the time, in the unit of `bars` in your data. With `show_in`, it is converted too | The end of the lane |
| `"where"` | Rows to use | All rows |
| `"keep"` | `"first"` or `"last"` event of each subject | All events |
| `"split"` | Column whose values have their own symbols | One symbol |
| `"symbol"` | One of the ten symbols below | Automatic |
| `"color"` | Name or code such as `"#c8553d"` | Automatic |
| `"fill"` | `False` for an open symbol | Filled, or open if another mark looks the same |
| `"text"` | Column with a text beside the symbol | No text |
| `"id"` | Subject column, if it has another name in `"data"` | The value of `id` |

### `marks=`, `"data"` and `"split"`: events from another table

`"split"` shows each value of a column with its own symbol:

```python
patients.plot.swimmer(
    "TRTDURM",
    marks={"Response starts": {"data": adrs, "day": "STARTM", "split": "AVALC"}},
)
```

### `marks=`, `"keep"`: the first or last event

`adtr` has a scan every two months. These are all scans with a decrease of the tumor size of at
least 30%:

```python
smaller = {"data": adtr, "day": "MONTH", "where": {"PCHG": "<=-30"}}
patients.plot.swimmer("TRTDURM", marks={"30% smaller": smaller})
```

Only the first and the last one. `"fill": False` draws an open symbol:

```python
patients.plot.swimmer(
    "TRTDURM",
    marks={
        "First": smaller | {"keep": "first", "symbol": "triangle"},
        "Last": smaller | {"keep": "last", "symbol": "down", "fill": False},
    },
)
```

### `marks=`, `"symbol"`: the symbols

```python
shapes = ["circle", "triangle", "down", "diamond", "square", "cross", "star", "plus"]
shapes += ["line", "arrow"]
one = pd.DataFrame(
    {"id": ["A"], "months": [11]} | {shape: [i] for i, shape in enumerate(shapes, 1)}
)
ts.plot.swimmer(
    one,
    "months",
    id="id",
    marks={shape: {"day": shape, "symbol": shape} for shape in shapes},
)
```

### `bars=` with a start and an end: several bars in one lane

Pass a dictionary with the data frame, the start and the end. `"color"` is a column of this data
frame. The doses are simulated, and the time is in days:

```python
doses = pd.DataFrame({
    "patient": ["P-1", "P-1", "P-1", "P-2", "P-2", "P-3", "P-4", "P-4"],
    "first_day": [1, 57, 85, 1, 29, 1, 1, 64],
    "last_day": [56, 84, 168, 28, 112, 98, 56, 91],
    "dose": [200, 100, 200, 200, 100, 200, 200, 150],
})
ts.plot.swimmer(
    doses,
    bars={"start": "first_day", "end": "last_day", "color": "dose"},
    id="patient",
    labels={"patient": "Patient", "dose": "Dose (mg)"},
    time_unit="days",
)
```

The order of the lanes depends on `bars`:

| `bars` | At the top |
|---|---|
| A column with a duration | The longest duration |
| `"start"` and `"end"`, numbers | The lane that ends last. A gap or a late start does not make the lane shorter |
| `"start"` and `"end"`, dates | The longest time from the first start to the last end |

With dates, the lanes show when each patient was treated. The days in `marks` are dates too:

```python
treated = pd.DataFrame({
    "patient": ["P-1", "P-2", "P-3", "P-4"],
    "first": pd.to_datetime(["2023-10-02", "2023-11-20", "2024-01-15", "2024-02-05"]),
    "last": pd.to_datetime(["2024-03-17", "2024-03-10", "2024-04-21", "2024-05-05"]),
    "response": pd.to_datetime(["2023-12-01", None, "2024-03-11", None]),
})
ts.plot.swimmer(
    treated,
    bars={"start": "first", "end": "last"},
    id="patient",
    marks={"Response": {"day": "response"}},
    labels={"patient": "Patient"},
    x_lines={"2024-02-01": "Protocol amendment"},
)
```

If the data frame is not the one of the subjects, add `"data"`. `"where"` selects its rows, and
`"id"` is its subject column:

```python
other = adrs.rename(columns={"USUBJID": "patient_no"})
patients.plot.swimmer(
    bars={
        "data": other,
        "id": "patient_no",
        "start": "STARTM",
        "end": "ENDM",
        "where": {"AVALC": ["CR", "PR"]},
        "color": "AVALC",
    },
    x_axis={"label": "Months"},
)
```

### `inner_bars=`: bars inside the lanes

The lane is the time on treatment. The thin bar inside is the time in response:

```python
patients.plot.swimmer(
    "TRTDURM",
    inner_bars={"data": adrs, "start": "STARTM", "end": "ENDM", "color": "AVALC"},
)
```

A column is possible too. The thin bar then starts at 0. Here, it ends at the last scan.
`labels` sets its name in the legend:

```python
scans = adtr.groupby("USUBJID", as_index=False).agg(LASTSCAN=("MONTH", "max"))
ts.plot.swimmer(
    adsl.merge(scans),
    "TRTDURM",
    id="USUBJID",
    where={"STAGE": "III", "AGE": ">=65", "TRT01P": "New drug"},
    color="BOR",
    inner_bars="LASTSCAN",
    labels={"LASTSCAN": "Until the last scan"},
)
```

### `end_text=`: text at the end of a lane

```python
patients.plot.swimmer("TRTDURM", end_text="BOR")
```

### `left_columns=`: columns next to the lanes

By default, the subject ID is shown. A dictionary sets the columns and their headings:

```python
patients.plot.swimmer(
    "TRTDURM",
    left_columns={"USUBJID": "Patient", "AGE": "Age", "SEX": "Sex"},
)
```

With a list, the headings come from `labels`:

```python
patients.plot.swimmer("TRTDURM", left_columns=["USUBJID", "BOR"])
```

`False` shows no columns:

```python
patients.plot.swimmer("TRTDURM", left_columns=False)
```

### `time_unit=` and `show_in=`: convert months to weeks

`time_unit` is the unit of your data, and `show_in` the unit of the axis. Both can be `"days"`,
`"weeks"`, `"months"` or `"years"`:

```python
patients.plot.swimmer("TRTDURM", time_unit="months", show_in="weeks")
```

The times in `marks` are converted too, so they stay in the unit of your data, here months:

```python
patients.plot.swimmer(
    "TRTDURM",
    time_unit="months",
    show_in="weeks",
    marks={"Death": {"day": "DTHMONTH", "symbol": "square"}},
)
```

### `x_axis=` and `x_lines=`: the axis of time

```python
patients.plot.swimmer(
    "TRTDURM",
    x_axis={"label": "Months on treatment", "ticks": "every 3", "max": 18},
    x_lines={12: "One year"},
)
```

### `panels=` and `per_page=`: many subjects

The trial has 160 subjects. `panels` creates a panel for each group, and `per_page` sets the
number of lanes in each panel on a page. Without `per_page`, the lanes are divided evenly: 45 subjects give
three pages of 15, and not two of 20 and one of 5. A page is as high as its lanes need:

```python
older = ts.subject_data(
    adsl, id="USUBJID", where={"AGE": ">=75"}, labels={"USUBJID": "Patient"}
)
older.plot.swimmer(
    "TRTDURM",
    panels="TRT01P",
    per_page=6,
    color="BOR",
    x_axis={"label": "Months"},
)
```

### `colors=` and `levels=`: colors, order and names

```python
patients.plot.swimmer(
    "TRTDURM",
    color="BOR",
    levels={"BOR": {"Response": ["CR", "PR"], "Stable": "SD", "Worse": "PD"}},
    colors={"Response": "#1b7f5a", "Stable": "#d9d9d9", "Worse": "#c8553d"},
)
```

[Shared parameters of all figures](index.md#shared-parameters)

### Errors

If `bars` is a dictionary, the color belongs inside it:

```{.python .error}
patients.plot.swimmer(
    bars={"data": adrs, "start": "STARTM", "end": "ENDM"}, color="AVALC"
)
```

A key that does not exist in `marks`. The message lists the possible ones:

```{.python .error}
patients.plot.swimmer(
    "TRTDURM", marks={"Death": {"day": "DTHMONTH", "symbol": "triangel"}}
)
```
