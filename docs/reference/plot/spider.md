{{signature}}

## See also

| | |
|---|---|
| [`plot.waterfall`](waterfall.md) | One bar for each subject, sorted by height |
| [`plot.swimmer`](swimmer.md) | One lane for each subject, with treatment and events |
| [`plot.lines`](lines.md) | One line for each subject |
| [Tumor response in oncology trials](../../guide/figures/cancer.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject and time. Two values of a subject at the same time
    raise an error. Select one with `where`.

`value`
:   Numeric column with the change from baseline, for example the percent change in tumor size. For
    values that are not a change, set `from_zero=False`.

`time`
:   Numeric column with the time, such as days or months, drawn to scale. For visits with names,
    such as `Week 8`, use [`ts.plot.lines`](lines.md).

`color`
:   What the color of the lines shows. Default: the groups in `by`.

    - A column of the subjects, for example `color="BOR"`, the best response.
    - A dictionary for a value in another data frame, for example `color={"data": adrs, "value":
      "AVALC"}`. It can also contain `"where"` to select rows, and `"id"` if the subject column has
      another name there.

    A subject can have only one value. Without a value, the line is dark with crosses.

`highlight`
:   Subjects to emphasize, with their ids as in the data, for example `highlight=["C-028", "C-114"]`,
    or a single id. Their lines are bold and labeled, all others are gray. Without groups, each of them
    has its own color and symbol.

`from_zero`
:   If `True`, each line starts at time 0 with a change of 0, which is added if the data start after
    baseline. A note says so. A line with a value at time 0 or before is not changed. Use `False`
    for values that are not a change, such as a weight, and for a log axis, which has no 0.

`time_unit`
:   Unit of the time in the data: `"days"`, `"weeks"`, `"months"` or `"years"`. It labels the axis
    and sets suitable ticks, such as every 6 months. Default: the axis shows the label of the
    column.

`show_in`
:   Unit to convert the times to, for example `time_unit="days", show_in="months"`. Requires
    `time_unit`. A month has 30.4375 days, a year 365.25 days. It also converts `marks`. Numbers in
    `x_axis` and `x_lines` are in the converted unit.

## Examples

The data come from a simulated cancer trial. `adsl` has one row for each subject. `adtr` has one
row for each scan: `PCHG` is the percent change of the tumor size, and `MONTH` the time. The
first examples show 28 subjects: stage III, on the new drug.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtr = pd.read_csv("data/cancer_adtr.csv")
adrs = pd.read_csv("data/cancer_adrs.csv")
names = {
    "PCHG": "Change in tumor size (%)",
    "MONTH": "Months",
    "BOR": "Best response",
    "TRT01P": "Treatment",
}
stage3 = ts.subject_data(
    adsl, id="USUBJID", where={"STAGE": "III", "TRT01P": "New drug"}, labels=names
)
```

### `value` and `time`: one line for each subject

```python
stage3.plot.spider(adtr, "PCHG", "MONTH")
```

Without `ts.subject_data`, set the columns of the subject and the groups. These are the 10
subjects with a complete response:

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

The response can be in another data frame. A subject without a row there has a dark line with
crosses:

```python
stage3.plot.spider(
    adtr,
    "PCHG",
    "MONTH",
    color={"data": adrs, "value": "AVALC"},
)
```

### `highlight=`: emphasize subjects

The highlighted lines are strong and labeled, and the others are gray. Without `color`, each one
has its own color and symbol:

```python
stage3.plot.spider(adtr, "PCHG", "MONTH", highlight=["C-028", "C-114"])
```

### `panels=`: one panel for each group

A single panel with 160 lines is not readable, so each group has its own:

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

### `y_lines=` and `x_lines=`: reference lines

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

The key of the dictionary is the name in the legend, with the number of subjects. `"day"` is the
column with the time, and the symbol is placed on the line at this time, between two values on the
straight line that joins them. Without `"day"`, it is placed at the end of the line:

```python
stage3.plot.spider(
    adtr,
    "PCHG",
    "MONTH",
    marks={
        "Response starts": {"data": adrs, "day": "STARTM", "symbol": "triangle"},
        "Treatment ongoing": {"where": {"EOTSTT": "ONGOING"}, "symbol": "arrow"},
    },
)
```

After the last value, the symbol stands at the height of this value, to the right of the line, for example
for a death months after the last scan:

```python
stage3.plot.spider(adtr, "PCHG", "MONTH", marks={"Death": {"day": "DTHMONTH"}})
```

`"split"` shows each value of a column with its own symbol. `"fill": False` draws an open
symbol. `"keep"` selects the `"first"` or `"last"` event of each subject:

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

[All keys of `marks`](swimmer.md#marks-day-an-event-on-its-day)

### `from_zero=`: start at the measured value

By default, each line starts at time 0 with a change of 0, even if your data begin with the
first scan. This would be wrong for values that are not changes, such as the weight of a chick,
so use `False`:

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

A linear axis always contains 0. A log axis starts at the smallest value, or at your own `"min"`:

```python
ts.plot.spider(
    chicks,
    "weight",
    "day",
    id="chick",
    where={"diet": "Diet 4"},
    from_zero=False,
    y_axis={"scale": "log", "min": 30},
    labels={"weight": "Weight (g)", "day": "Day"},
)
```

### `time_unit=` and `show_in=`: convert months to weeks

`time_unit` is the unit of your data, and `show_in` the unit of the axis. Both can be `"days"`,
`"weeks"`, `"months"` or `"years"`:

```python
stage3.plot.spider(adtr, "PCHG", "MONTH", time_unit="months", show_in="weeks")
```

### `numbers_below=`: the number of subjects below the axis

`"n"` is the number of subjects whose line reaches the time of the tick mark:

```python
stage3.plot.spider(adtr, "PCHG", "MONTH", numbers_below="n")
```

### `x_axis=` and `y_axis=`: the axes

Lines are cut at the limits of the axis. The note states how many values are not visible:

```python
stage3.plot.spider(
    adtr,
    "PCHG",
    "MONTH",
    x_axis={"ticks": "every 4", "label": "Months since the start"},
    y_axis={"min": -100, "max": 60, "ticks": "every 20"},
)
```

### `symbols=`, `colors=` and `levels=`: the style of the groups

`symbols` takes a string for all groups, or a dictionary:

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

[Shared parameters of all figures](index.md#shared-parameters)

### Errors

Two values of one subject at the same time:

```{.python .error}
twice = pd.concat([adtr, adtr.assign(PCHG=adtr["PCHG"] + 1)])
stage3.plot.spider(twice, "PCHG", "MONTH")
```

An ID that is not in the figure:

```{.python .error}
stage3.plot.spider(adtr, "PCHG", "MONTH", highlight=["C-28"])
```
