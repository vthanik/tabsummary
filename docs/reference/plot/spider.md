{{signature}}

## See also

| | |
|---|---|
| [`plot.waterfall`](waterfall.md) | One bar for each subject, sorted by height |
| [`plot.swimmer`](swimmer.md) | One lane for each subject, with treatment and events |
| [`plot.lines`](lines.md) | One line for each subject |
| [Change a figure](../figure.md) | Legend, axes, colors, texts and size: a method for each part |
| [Tumor response in oncology trials](../../guide/figures/cancer.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with one row for each subject and time. Two values of a subject at the same time
    raise an error. Select one with `where`.

`y`
:   Numeric variable with the change from baseline, for example `"PCHG"`, the percent change in tumor size.
    The change is not calculated for you. For values that are not a change, set `from_zero=False`.

`x`
:   Numeric variable with the time, for example `x="MONTH"`, drawn to scale. For visits with names, such as
    `"Visit 2"`, use [`ts.plot.lines`](lines.md).

`color`
:   What the color of the lines shows. Default: the groups in `by`.

    - A variable of the subjects, for example `color="BOR"`, the best response.
    - A dictionary for a value in another data frame, for example `color={"data": adrs, "value":
      "AVALC"}`. It can also contain `"where"` to select rows, and `"id"` if the subject variable has
      another name there.

    A subject can have only one value. Without a value, the line is dark with crosses.

`highlight`
:   Subjects to emphasize, with their ids as in the data, for example `highlight=["C-028", "C-114"]`, or a
    single id. Their lines are thicker and have a name, all others are gray. Without groups, each of them
    has its own color.

`marks`
:   Events as symbols on the lines. The key is the name in the legend, and the value is the variable with the
    time of the event, for example `marks={"Death": "DTHMONTH"}`. A dictionary says more:

    | Word | Description | Default |
    |---|---|---|
    | `"day"` | Variable with the time of the event | The end of the line |
    | `"where"` | Rows to use, as in `where` | All rows |
    | `"data"` | Another data frame with the event | The data frame of the subjects |
    | `"keep"` | `"first"` or `"last"` event of each subject | All events |
    | `"split"` | Variable whose values have a symbol each | One symbol |
    | `"text"` | Variable with a text beside the symbol | No text |
    | `"id"` | Variable with the subject, if it has another name in `"data"` | The variable in `id` |

    Between two values, the symbol stands on the line that joins them. After the last value, it stands at the
    height of this value. [`.marks()`](#marks-another-symbol-or-color) changes the symbols.

`from_zero`
:   If `True`, each line starts at time 0 with a change of 0, which is added if the data start after
    baseline. A note says so. A line with a value at time 0 or before is not changed. Use `False`
    for values that are not a change, such as a weight, and for a log axis, which has no 0.

`time_unit`
:   Unit of the time in the data: `"days"`, `"weeks"`, `"months"` or `"years"`. It stands in the label of the
    axis and sets suitable ticks, such as every 6 months.

`display_unit`
:   Unit to convert the times to, for example `time_unit="days", display_unit="months"`. A month has 30.4375 days,
    a year 365.25 days. The times in `marks` are converted too.

## Examples

`scans` comes from a simulated cancer trial and has one row for each scan: `PCHG` is the percent change in
tumor size, and `MONTH` the time. `cancer` has one row for each subject, and `responses` one row for each
confirmed response.

```python
import pandas as pd
import tabsummary as ts

cancer = pd.read_csv("data/cancer_adsl.csv")
scans = pd.read_csv("data/cancer_adtr.csv")
responses = pd.read_csv("data/cancer_adrs.csv")
names = {
    "PCHG": "Change in tumor size (%)",
    "MONTH": "Months",
    "BOR": "Best response",
}
```

### `y=` and `x=`: one line for each subject

`id` is the variable that identifies the subject. These are the 10 subjects with a complete response. `y` is the
second parameter, so its name can be left out, as in the next examples:

```python
ts.plot.spider(
    scans, y="PCHG", x="MONTH", id="USUBJID", where={"AVALC": "CR"}, labels=names
)
```

### `color=`: the recorded response

With `ts.subject_data` you say only once who is in the figure and what the variables are called. The next
examples show the 28 subjects with stage III on the new drug:

```python
stage3 = ts.subject_data(
    cancer, id="USUBJID", where={"STAGE": "III", "TRT01P": "New drug"}, labels=names
)
stage3.plot.spider(scans, "PCHG", x="MONTH", color="BOR")
```

The response can be in another data frame. A subject without a row there is "Not recorded":

```python
stage3.plot.spider(
    scans,
    "PCHG",
    x="MONTH",
    color={"data": responses, "value": "AVALC"},
    labels={"AVALC": "Confirmed response"},
)
```

### `.add_refline()`: lines at +20% and -30%

There is always a line at 0. For RECIST, -30% is the limit for a partial response, and +20% for a
progression:

```python
stage3.plot.spider(scans, "PCHG", x="MONTH", color="BOR").add_refline(
    y=20, label="+20%"
).add_refline(y=-30, label="-30%")
```

### `marks=`: events on the lines

`"day"` is the variable with the time of the event. Without it, the symbol stands at the end of the line:

```python
events = {
    "Response starts": {"data": responses, "day": "STARTM"},
    "Treatment ongoing": {"where": {"EOTSTT": "ONGOING"}},
}
marked = stage3.plot.spider(scans, "PCHG", x="MONTH", marks=events)
marked
```

`"keep"` selects the first or the last event of each subject:

```python
grown = {"data": scans, "day": "MONTH", "where": {"PCHG": ">=20"}, "keep": "first"}
stage3.plot.spider(
    scans, "PCHG", x="MONTH", marks={"First time 20% larger": grown, "Death": "DTHMONTH"}
)
```

### `.marks()`: another symbol or color

`group` is the name of the event. An arrow says that something goes on:

```python
marked.marks(group="Treatment ongoing", marker="arrow", color="black")
```

### `highlight=`: emphasize subjects

```python
stage3.plot.spider(scans, "PCHG", x="MONTH", highlight=["C-028", "C-114"])
```

### `panels=`: a plot for each group

The lines of all subjects in one plot cannot be read, so each group has its own. All plots have the same axes and colors:

```python
patients = ts.subject_data(
    cancer,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels=names,
)
patients.plot.spider(scans, "PCHG", x="MONTH", panels="TRT01P", color="BOR")
```

### `from_zero=`: values that are not a change

By default, each line starts at time 0 with a change of 0, also if your data begin with the first scan.
This would be wrong for the weight of a chick:

```python
chicks = pd.read_csv("data/chicks.csv")
ts.plot.spider(
    chicks,
    "weight",
    x="day",
    id="chick",
    where={"diet": "Diet 4", "day": ">=4"},
    from_zero=False,
    labels={"weight": "Weight (g)", "day": "Day"},
)
```

### `time_unit=` and `display_unit=`: another unit of time

`time_unit` is the unit in the data, and `display_unit` the one in the figure:

```python
stage3.plot.spider(scans, "PCHG", x="MONTH", time_unit="months", display_unit="weeks")
```

### `.axis_table()`: the number of subjects below the axis

`"n"` counts the subjects whose line reaches the time of the tick mark:

```python
stage3.plot.spider(scans, "PCHG", x="MONTH").axis_table("n")
```

### `.points()`, `.group()` and the axes

With more than 12 lines, the values have no symbols until you ask for them:

```python
stage3.plot.spider(
    scans,
    "PCHG",
    x="MONTH",
    color="SEX",
    levels={"SEX": {"Women": "F", "Men": "M"}},
    labels={"SEX": "Sex"},
).points(markersize=4).group("Women", color="#7B3FA0").group(
    "Men", color="#E07B00"
).x_axis(ticks="every 4").y_axis(limits=(-100, 60))
```

[Shared parameters of all figures](index.md#shared-parameters)

### Errors

Two values of one subject at the same time:

```{.python .error}
twice = pd.concat([scans, scans.assign(PCHG=scans["PCHG"] + 1)])
stage3.plot.spider(twice, "PCHG", x="MONTH")
```

An id that is not in the figure:

```{.python .error}
stage3.plot.spider(scans, "PCHG", x="MONTH", highlight=["C-28"])
```
