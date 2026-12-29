{{signature}}

## See also

| | |
|---|---|
| [`plot.waterfall`](waterfall.md) | Only the best change, one bar for each patient |
| [`plot.swimmer`](swimmer.md) | How long each patient was treated, and what happened |
| [`plot.lines`](lines.md) | One line for each person, for laboratory values and weights |
| [Figures for cancer trials](../../guide/figures/cancer.md) | The guide to these figures |

## Parameters

`data`
:   The table with one row for each patient and time. Two values of a patient at the same time stop
    the figure. Choose one of them with `where=`.

`value`
:   The column with the change from the start, for example of the tumor size in percent. It gives
    the height of the line. For values that are not a change, also write `from_zero=False`.

`time`
:   The column with the time. It must hold numbers, such as days or months, because the distances on
    the axis are true. For visits with a text, such as "Week 8", use [`ts.plot.lines`](lines.md).

`color`
:   What the color of a line means.

    - A column of the patients: `color="BOR"`.
    - A dictionary, if the value is in another table: `color={"data": adrs, "value": "AVALC"}`. It
      can also have `"where"` to choose rows, and `"id"` if the patient has another name there.

    Each patient can have only one value. A patient without one gets a dark line with
    crosses. If you leave it
    out, the groups of `by=` give the colors. Without groups all lines have one color.

`highlight`
:   The patients that you want to talk about. Their lines are strong and have the id at the end. All
    others are grey. Without groups each of these lines has its own color and symbol.

    - A list of ids: `highlight=["C-028", "C-114"]`.
    - One id: `highlight="C-028"`.

    Write each id as it is in your data. If you leave it out, all lines are the same.

`from_zero`
:   Where a line begins.

    - `True`: at time 0 with a change of 0. Often the table has only the scans after the start, so
      this point is added, and a note says so. A line that already has a value at time 0 or before
      stays as it is.
    - `False`: at the first value in your data. Write this if the value is not a change, for example
      a weight.

`time_unit`
:   The unit of the time in your data: `"days"`, `"weeks"`, `"months"` or `"years"`. The axis then
    has this name, and its steps fit the unit.

    If you leave it out, the axis gets the label of the column, and nothing is changed.

`show_in`
:   The unit that the reader sees, if it is another one: `time_unit="months", show_in="weeks"`. It
    takes the same four words. A month has 30.4375 days and a year 365.25 days. The days of `marks=`
    are changed too. It needs `time_unit=`.

    Numbers in `x_axis=` and `x_lines=` are in the unit that the reader sees.

## Examples

A made-up cancer trial. `adsl` has one row for each patient. `adtr` has one row for each scan:
`PCHG` is the change of the tumor size in percent, `MONTH` the time. The first examples show 28
patients: stage III, on the new drug.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtr = pd.read_csv("data/cancer_adtr.csv")
adrs = pd.read_csv("data/cancer_adrs.csv")
names = {
    "PCHG": "Change of the tumor size (%)",
    "MONTH": "Months",
    "BOR": "Best response",
    "TRT01P": "Treatment",
}
stage3 = ts.subject_data(
    adsl, id="USUBJID", where={"STAGE": "III", "TRT01P": "New drug"}, labels=names
)
```

### `value` and `time`: one line for each patient

```python
stage3.plot.spider(adtr, "PCHG", "MONTH")
```

Without `ts.subject_data`, name the column with the patient and the groups. These are the 10
patients with a complete response:

```python
ts.plot.spider(
    adtr,
    "PCHG",
    time="MONTH",
    id="USUBJID",
    by="TRT01P",
    where={"AVALC": "CR"},
    labels=names,
)
```

### `color=`: the recorded response

```python
stage3.plot.spider(adtr, "PCHG", "MONTH", color="BOR")
```

The response can be in another table. A patient without a row there gets a dark line
with crosses:

```python
stage3.plot.spider(
    adtr,
    "PCHG",
    "MONTH",
    color={"data": adrs, "value": "AVALC"},
)
```

### `highlight=`: a few patients that you want to talk about

Their lines are strong and have a name. Without `color=`, each has its own color and symbol. The
others are grey:

```python
stage3.plot.spider(adtr, "PCHG", "MONTH", highlight=["C-028", "C-114"])
```

### `panels=`: a small figure for each group

160 lines in one figure cannot be read:

```python
patients = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels=names,
)
patients.plot.spider(adtr, "PCHG", "MONTH", panels="TRT01P", color="BOR")
```

### `y_lines=` and `x_lines=`: lines with a text

```python
stage3.plot.spider(
    adtr,
    "PCHG",
    "MONTH",
    y_lines={20: "+20%", -30: "-30%"},
    x_lines={6: "Main analysis"},
)
```

### `marks=`: events on the lines

The name that you write is the name in the legend, with the number of patients. `"day"` is the
column with the time, and the symbol stands on the line at this time. A mark without `"day"` stands
at the end of the line:

```python
stage3.plot.spider(
    adtr,
    "PCHG",
    "MONTH",
    marks={
        "Response starts": {"data": adrs, "day": "STARTM", "symbol": "triangle"},
        "Treatment goes on": {"where": {"EOTSTT": "ONGOING"}, "symbol": "arrow"},
    },
)
```

`"split"` gives each value of a column its own symbol. `"fill": False` gives an empty one. `"keep"`
takes only the `"first"` or the `"last"` time of each patient:

```python
grown = {"data": adtr, "day": "MONTH", "where": {"PCHG": ">=20"}, "keep": "first"}
stage3.plot.spider(
    adtr,
    "PCHG",
    "MONTH",
    marks={
        "Response": {"data": adrs, "day": "STARTM", "split": "AVALC", "fill": False},
        "First time 20% larger": grown | {"symbol": "square", "color": "black"},
    },
)
```

[All words of `marks=`](swimmer.md#marks-day-an-event-on-its-day)

### `from_zero=`: values that are not a change

Each line starts at time 0 with a change of 0, also when your data begin with the first scan. For
the weight of a chick this would be wrong, so write `False`:

```python
chicks = pd.read_csv("data/chicks.csv")
ts.plot.spider(
    chicks,
    "weight",
    "day",
    id="chick",
    where={"diet": "Diet 4", "day": ">=4"},
    from_zero=False,
    labels={"weight": "Weight (g)", "day": "Day"},
)
```

### `time_unit=` and `show_in=`: from months to weeks

`time_unit=` is the unit of your data. `show_in=` is the unit that you want to see. Both can be
`"days"`, `"weeks"`, `"months"` or `"years"`:

```python
stage3.plot.spider(adtr, "PCHG", "MONTH", time_unit="months", show_in="weeks")
```

### `numbers_below=`: how many patients are left?

`"n"` counts the patients whose line reaches each mark of the axis:

```python
stage3.plot.spider(adtr, "PCHG", "MONTH", numbers_below="n")
```

### `x_axis=` and `y_axis=`: the axes

A line that goes beyond the axis is cut there. The note counts the values that cannot be seen:

```python
stage3.plot.spider(
    adtr,
    "PCHG",
    "MONTH",
    x_axis={"ticks": "every 4", "label": "Months since the start"},
    y_axis={"min": -100, "max": 60, "ticks": "every 20"},
)
```

### `symbols=`, `colors=` and `levels=`: how the groups look

`symbols=` takes one word for all groups, or a dictionary:

```python
stage3.plot.spider(
    adtr,
    "PCHG",
    "MONTH",
    color="SEX",
    levels={"SEX": {"Women": "F", "Men": "M"}},
    labels={"SEX": "Sex"},
    symbols={"Women": "circle", "Men": "square"},
    colors={"Women": "#7B3FA0", "Men": "#E07B00"},
)
```

[All words that figures share](index.md#words-of-all-figures)

### When something is wrong

Two values of one patient at the same time stop the figure:

```{.python .error}
twice = pd.concat([adtr, adtr.assign(PCHG=adtr["PCHG"] + 1)])
stage3.plot.spider(twice, "PCHG", "MONTH")
```

An id that is not in the figure stops too:

```{.python .error}
stage3.plot.spider(adtr, "PCHG", "MONTH", highlight=["C-28"])
```
