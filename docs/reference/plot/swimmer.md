{{signature}}

## See also

| | |
|---|---|
| [`plot.waterfall`](waterfall.md) | The best change of the tumor size, one bar for each patient |
| [`plot.spider`](spider.md) | The change over time, one line for each patient |
| [`plot.timeline`](timeline.md) | One patient alone, with everything that lasted some time |
| [Figures for cancer trials](../../guide/figures/cancer.md) | The guide to these figures |

## Parameters

`data`
:   The table with one row for each patient. After `ts.subject_data` you can leave it out:
    `patients.plot.swimmer("TRTDURM")`.

`bars`
:   How long the lanes are.

    - A column with a length: `bars="TRTDURM"`. Each patient has one bar, and it starts at 0.
    - A dictionary, for several bars in a lane, such as the doses:
      `bars={"data": doses, "start": "first_day", "end": "last_day", "color": "dose"}`.

    The words of the dictionary:

    - `"end"`: the column with the end of the bar. This word must be there.
    - `"start"`: the column with the start. Without it, each bar starts at 0.
    - `"color"`: a column of the same table. Each of its values gets a color.
    - `"data"`: the table with the bars, if it is another one than `data`.
    - `"where"`: which of its rows, `{"AVALC": ["CR", "PR"]}`.
    - `"id"`: the column with the patient, if this table calls it something else.

    The lane that ends last stands at the top. A bar without a start or an end is not drawn, and a
    note counts it.

`color`
:   The color of the lanes, if `bars=` is a column.

    - A column of the patients: `color="BOR"`.
    - A dictionary, if the value is in another table: `color={"data": adrs, "value": "AVALC"}`. It
      can also have `"where"` to choose rows, and `"id"` if the patient has another name there.

    Each patient can have only one value. A patient without one gets a white lane. If you leave it
    out, the groups of `by=` give the colors. With a dictionary in `bars=`, write `"color"` in that
    dictionary and not here.

`inner_bars`
:   Thinner bars inside the lanes, for example the time with a response inside the time on
    treatment.

    - A dictionary with the same words as in `bars=`:
      `inner_bars={"data": adrs, "start": "STARTM", "end": "ENDM", "color": "AVALC"}`.
    - A column with a length: `inner_bars="LASTSCAN"`. The thin bar starts at 0.

    Use the same unit of time as in `bars=`. A thin bar without `"color"` is dark. In the legend it
    has the name of the column with its end, so give this column a clear name in `labels=`.

`end_text`
:   A column whose text is printed at the end of each lane: `end_text="BOR"`. An empty cell prints
    nothing. If you leave it out, no text is printed.

`left_columns`
:   What stands left of the lanes.

    - Nothing written: the id of the patient.
    - A dictionary, `{"USUBJID": "Patient", "AGE": "Age"}`: the column in your data stands first,
      your heading second.
    - A list, `["USUBJID", "BOR"]`: the headings come from `labels=`.
    - One name: `left_columns="AGE"`.
    - `False`: no column.

`time_unit`
:   The unit of the time in your data: `"days"`, `"weeks"`, `"months"` or `"years"`. The axis then
    has this name, and its steps fit the unit, for example 28 days or 12 weeks.

    If you leave it out, nothing is changed. The axis gets the label of the column in `bars=`, or
    "Time" if `bars=` is a dictionary.

    With `"days"` and a `"start"`, a bar goes from the start of its first day to the end of its last
    day. Day 5 to day 7 are three days.

`show_in`
:   The unit that the reader sees, if it is another one: `time_unit="days", show_in="months"`. It
    takes the same four words. A month has 30.4375 days and a year 365.25 days. The bars,
    `inner_bars=` and `marks=` are all changed. It needs `time_unit=`.

    Numbers in `x_axis=` and `x_lines=` are in the unit that the reader sees.

## Examples

A made-up cancer trial. `adsl` has one row for each patient, with the months on treatment in
`TRTDURM`. `adrs` has the start and the end of each response, and `adtr` one row for each scan. To
keep the figures small, the examples show 11 patients: 65 years or older, stage III, on the new
drug.

```python
import pandas as pd
import tabular_summary as ts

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

### `bars=`: one lane for each patient

The longest lane stands at the top:

```python
patients.plot.swimmer("TRTDURM")
```

Without `ts.subject_data`, name the column with the patient in the call:

```python
ts.plot.swimmer(
    adsl,
    "TRTDURM",
    id="USUBJID",
    where={"STAGE": "III", "AGE": ">=65", "TRT01P": "New drug"},
)
```

### `color=`: a color for each lane

Name a column of the patients. Without `color=` the groups of `by=` give the colors:

```python
patients.plot.swimmer("TRTDURM", color="BOR")
```

The column can be in another table. A patient without a row there gets a white lane:

```python
patients.plot.swimmer(
    "TRTDURM",
    color={"data": adrs, "value": "AVALC"},
)
```

### `marks=`, `"day"`: an event on its day

The name that you write is the name in the legend. The number after it counts the patients. `"day"`
is the column with the time. An empty day means that it did not happen. `"where"` chooses the rows.
A mark without `"day"` stands at the end of the lane:

```python
patients.plot.swimmer(
    "TRTDURM",
    color="BOR",
    marks={
        "Death": {"day": "DTHMONTH", "symbol": "square", "color": "black"},
        "Treatment goes on": {"where": {"EOTSTT": "ONGOING"}, "symbol": "arrow"},
    },
)
```

| Word in `marks=` | What it says | If you leave it out |
|---|---|---|
| `"data"` | The table with the event | The table of the patients |
| `"day"` | The column with the time, in the unit of `bars=` | The end of the lane |
| `"where"` | Which rows | All rows |
| `"keep"` | `"first"` or `"last"` for each patient | All of them |
| `"split"` | A column. Each of its values gets its own symbol | One symbol |
| `"symbol"` | One of the ten symbols below | Chosen for you |
| `"color"` | A name or `"#c8553d"` | Chosen for you |
| `"fill"` | `False` gives an empty symbol | Full, or empty if another mark looks the same |
| `"id"` | The column with the patient, if `"data"` calls it something else | The `id=` of the patients |

### `marks=`, `"data"` and `"split"`: events from another table

`"split"` gives each value of a column its own symbol:

```python
patients.plot.swimmer(
    "TRTDURM",
    marks={"Response starts": {"data": adrs, "day": "STARTM", "split": "AVALC"}},
)
```

### `marks=`, `"keep"`: only the first, or the last

`adtr` has a scan every two months. All scans where the tumor was at least 30% smaller:

```python
smaller = {"data": adtr, "day": "MONTH", "where": {"PCHG": "<=-30"}}
patients.plot.swimmer("TRTDURM", marks={"30% smaller": smaller})
```

Only the first and the last one. `"fill": False` gives an empty symbol:

```python
patients.plot.swimmer(
    "TRTDURM",
    marks={
        "First": smaller | {"keep": "first", "symbol": "triangle"},
        "Last": smaller | {"keep": "last", "symbol": "down", "fill": False},
    },
)
```

### `marks=`, `"symbol"`: all symbols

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

Give a dictionary with the table, the start and the end. `"color"` is a column of that table. These
doses are made up, in days:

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

With another table than the one of the patients, add `"data"`. `"where"` chooses its rows, and
`"id"` names the patient there:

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

### `inner_bars=`: thin bars inside the lanes

The lane is the time on treatment. The thin bar inside is the time with a response:

```python
patients.plot.swimmer(
    "TRTDURM",
    inner_bars={"data": adrs, "start": "STARTM", "end": "ENDM", "color": "AVALC"},
)
```

A column works too. The thin bar then starts at 0. Here it ends at the last scan. `labels=` gives it
a name for the legend:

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

### `end_text=`: a text at the end of the lane

```python
patients.plot.swimmer("TRTDURM", end_text="BOR")
```

### `left_columns=`: columns beside the lanes

Without it, the id stands there. A dictionary names the columns and their headings:

```python
patients.plot.swimmer(
    "TRTDURM",
    left_columns={"USUBJID": "Patient", "AGE": "Age", "SEX": "Sex"},
)
```

A list takes the headings from `labels=`:

```python
patients.plot.swimmer("TRTDURM", left_columns=["USUBJID", "BOR"])
```

`False` shows none:

```python
patients.plot.swimmer("TRTDURM", left_columns=False)
```

### `time_unit=` and `show_in=`: from months to weeks

`time_unit=` is the unit of your data. `show_in=` is the unit that you want to see. Both can be
`"days"`, `"weeks"`, `"months"` or `"years"`:

```python
patients.plot.swimmer("TRTDURM", time_unit="months", show_in="weeks")
```

### `x_axis=` and `x_lines=`: the axis of time

```python
patients.plot.swimmer(
    "TRTDURM",
    x_axis={"label": "Months on treatment", "ticks": "every 3", "max": 18},
    x_lines={12: "One year"},
)
```

### `panels=` and `per_page=`: many patients

The trial has 160 patients. `panels=` gives each group its own small figure. `per_page=` says how
many lanes each of them has on one page. Without it a page holds up to 20:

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

### `colors=` and `levels=`: your own colors, order and names

```python
patients.plot.swimmer(
    "TRTDURM",
    color="BOR",
    levels={"BOR": {"Response": ["CR", "PR"], "Stable": "SD", "Worse": "PD"}},
    colors={"Response": "#1b7f5a", "Stable": "#d9d9d9", "Worse": "#c8553d"},
)
```

[All words that figures share](index.md#words-of-all-figures)

### When something is wrong

With a dictionary in `bars=`, the color belongs in the dictionary:

```{.python .error}
patients.plot.swimmer(
    bars={"data": adrs, "start": "STARTM", "end": "ENDM"}, color="AVALC"
)
```

A word that `marks=` does not know stops, and the message shows the right ones:

```{.python .error}
patients.plot.swimmer(
    "TRTDURM", marks={"Death": {"day": "DTHMONTH", "symbol": "triangel"}}
)
```
