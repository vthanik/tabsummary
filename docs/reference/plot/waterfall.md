{{signature}}

## See also

| | |
|---|---|
| [`plot.spider`](spider.md) | Change from baseline over time, one line for each subject |
| [`plot.swimmer`](swimmer.md) | One lane for each subject, with treatment and events |
| [`plot.bars`](bars.md) | How many subjects have each response |
| [Change a figure](../figure.md) | Legend, axes, colors, texts and size: a method for each part |
| [Tumor response in oncology trials](../../guide/figures/cancer.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with one row for each subject. Several rows are possible if you select one with `where`, or
    tell them apart with `pair`. After [`ts.subject_data`](../subject_data.md), you can leave it out if the
    variable is in the data frame of the subjects, for example `patients.plot.waterfall("BESTCHG")`.

`y`
:   Numeric variable with the height of the bars, for example `"BESTCHG"`, the best percent change in tumor
    size. The bars are sorted from the highest to the lowest, unless `sort` says otherwise. A subject without a value has no bar, and a
    note counts these subjects.

    The best change is not calculated for you. If your data have a row for each scan, calculate it first.

`color`
:   What the color of the bars shows, usually the recorded response. Default: the groups in `by`. It never
    follows from the height of a bar, because a new lesion can make the response worse although the tumor
    shrinks.

    - A variable of the subjects or of `data`, for example `color="BOR"`, the best response.
    - A dictionary for a value in another data frame, for example `color={"data": adrs, "value":
      "AVALC", "where": {"PARAMCD": "BOR"}}`. `"value"` is required. `"where"` selects rows, and `"id"`
      names the variable with the subject if it has another name there.

    A subject can have only one value. A subject without a value has a white bar. The responses CR, PR, SD,
    PD and NE have a fixed order and fixed colors.

`pair`
:   Variable that tells the bars of a subject apart, for example `pair="MONTH"`, the month of the scan. The
    bars stand side by side, the first one plain and the others with a pattern. The higher bar decides the
    place of the subject. Select the bars with `where`, and set their order and names in `levels`.

`sort`
:   `"alphabetical"`: the bars in the order of the ids. Default: the highest bar at the left.

`sort_by`
:   Variable that sets the order of the bars. Write it in place of `sort`, not beside it.

    - A variable of the subjects or of `data`, for example `sort_by="BOR"`, the best response. It needs one value
      for each subject. The responses are in their order CR, PR, SD, PD, and `levels` can set another one.
      Subjects with the same value stay in the default order. Subjects without a value are last, and a
      note counts them.
    - A list, for example `sort_by=["BOR", "BESTCHG"]`: by the first variable, and within its values by the next.

    For an order of your own, list the subjects in `levels`, for example `levels={"USUBJID": ["C-024",
    "C-010"]}`. Only these are then shown.

`ascending`
:   Direction of `sort` or `sort_by`. `True`, the default for a variable: the smallest value or the first category is at
    the left. `False`: the largest. With a list in `sort_by`, one for each variable, for example `ascending=[True,
    False]`. Without `sort` and `sort_by`, `ascending=True` puts the lowest bar at the left.

`marks`
:   Symbols at the end of the bars. The key is the name in the legend, and the value says which subjects have
    the symbol, for example `marks={"Died": {"where": {"DTHFL": "Y"}}}`. These words are possible:

    | Word | Description | Default |
    |---|---|---|
    | `"where"` | Rows to use, as in `where` | All rows |
    | `"data"` | Another data frame with the event | The data frame of the subjects |
    | `"split"` | Variable whose values have a symbol each | One symbol |
    | `"id"` | Variable with the subject, if it has another name in `"data"` | The variable in `id` |

    [`.marks()`](#marks-another-symbol-or-color) changes the symbols.

## Examples

`cancer` is a simulated cancer trial with one row for each subject. `BESTCHG` is the best percent change in
tumor size, and `BOR` the best response that the investigator recorded. `scans` has one row for each scan, and
`responses` one row for each confirmed response.

```python
import pandas as pd
import tabsummary as ts

cancer = pd.read_csv("data/cancer_adsl.csv")
scans = pd.read_csv("data/cancer_adtr.csv")
responses = pd.read_csv("data/cancer_adrs.csv")
```

### `y=`: one bar for each subject

`id` is the variable that identifies the subject. The data frame has a row for each patient of a study on
anorexia, with the weight before and after the therapy. `y` is the second parameter, so its name can be left out,
as in the next examples:

```python
anorexia = pd.read_csv("data/anorexia.csv")
anorexia["gain"] = anorexia["after"] - anorexia["before"]
ts.plot.waterfall(
    anorexia, y="gain", id="patient", labels={"gain": "Weight gain (lb)"}
)
```

`by` is the variable with the groups. Each group has its own color:

```python
ts.plot.waterfall(
    anorexia,
    "gain",
    id="patient",
    by="therapy",
    labels={"gain": "Weight gain (lb)"},
)
```

### `color=`: the recorded response

With `ts.subject_data` you say only once who is in the figure and what the variables are called. The next
examples show the 28 subjects with stage III on the new drug:

```python
stage3 = ts.subject_data(
    cancer,
    id="USUBJID",
    where={"STAGE": "III", "TRT01P": "New drug"},
    labels={"BESTCHG": "Best change in tumor size (%)", "BOR": "Best response"},
)
stage3.plot.waterfall("BESTCHG", color="BOR")
```

CR is a complete response, PR a partial response, SD stable disease and PD progressive disease. The legend
counts the subjects of each response. The note says how many subjects have no bar.

If the response is in another data frame, name the data frame and the variable. A subject without a row there has
a white bar:

```python
stage3.plot.waterfall(
    "BESTCHG",
    color={"data": responses, "value": "AVALC", "where": {"AVALC": ["CR", "PR"]}},
    labels={"AVALC": "Confirmed response"},
)
```

### `sort=` and `sort_by=`: the order of the bars

The bars of each response together, and within a response from the highest to the lowest:

```python
stage3.plot.waterfall("BESTCHG", color="BOR", sort_by="BOR")
```

`sort="alphabetical"` puts the bars in the order of the ids:

```python
stage3.plot.waterfall("BESTCHG", color="BOR", sort="alphabetical")
```

### `ascending=`: turn the order around

`ascending=True` puts the smallest first:

```python
stage3.plot.waterfall("BESTCHG", color="BOR", ascending=True)
```

With a variable in `sort`, the smallest value is first by default. `ascending=False` puts the largest first, here
the oldest subject:

```python
stage3.plot.waterfall("BESTCHG", color="BOR", sort_by="AGE", ascending=False)
```

### `.add_refline()`: lines at +20% and -30%

There is no line without it. For RECIST, -30% is the limit for a partial response, and +20% for a
progression:

```python
stage3.plot.waterfall("BESTCHG", color="BOR").add_refline(
    y=20, label="+20%"
).add_refline(y=-30, label="-30%")
```

### `marks=`: a symbol at the end of a bar

The key is the name in the legend, and `"where"` selects the subjects:

```python
events = {
    "Treatment ongoing": {"where": {"EOTSTT": "ONGOING"}},
    "Died": {"where": {"DTHMONTH": ">0"}},
}
stage3.plot.waterfall("BESTCHG", color="BOR", marks=events)
```

`"data"` takes the event from another data frame. `"split"` gives each value of a variable its own symbol:

```python
stage3.plot.waterfall(
    "BESTCHG",
    marks={
        "Confirmed": {"data": responses, "split": "AVALC"},
        "ECOG 2": {"where": {"ECOG": 2}},
    },
)
```

### `.marks()`: another symbol or color

`group` is the name of the mark. `"open circle"` is a circle that is not filled. All symbols are in the
[list of symbols](../../guide/figures/line-styles.md#symbols).

```python
stage3.plot.waterfall("BESTCHG", color="BOR", marks=events).marks(
    group="Treatment ongoing", marker="open circle", color="black"
).marks(group="Died", marker="x", color="black")
```

### Outlines around the bars

`edgecolor` is the color of the outline and `linewidth` its width. With many subjects, a thin line is enough:

```python
everybody = ts.subject_data(cancer, id="USUBJID", by="TRT01P", where={"ITTFL": "Y"})
everybody.plot.waterfall("BESTCHG", color="BOR").bars(edgecolor="black", linewidth=0.3)
```

### `.data_labels()`: the value of each bar

```python
stage3.plot.waterfall("BESTCHG", color="BOR").data_labels()
```

With one decimal:

```python
stage3.plot.waterfall("BESTCHG", color="BOR").data_labels(format=".1f")
```

### `.y_axis(limits=)`: cut long bars

One very long bar makes all others small. `limits` cuts it, and its value is printed above it. The axis must
contain 0, because each bar starts there:

```python
stage3.plot.waterfall("BESTCHG", color="BOR").y_axis(
    limits=(None, 40), ticks="every 20"
)
```

### `pair=`: two bars for each subject

`scans` has a row for each scan. `where` selects two of them, and `pair` is the variable that tells them apart:

```python
stage3.plot.waterfall(
    scans,
    "PCHG",
    where={"MONTH": [2, 12]},
    pair="MONTH",
    levels={"MONTH": {"Month 2": 2, "Month 12": 12}},
    labels={"PCHG": "Change in tumor size (%)"},
)
```

A subject without the second scan has one bar and a gap.

### `panels=`: a plot for each group

The colors mean the same in all plots, and the legend counts the subjects of all plots:

```python
patients = ts.subject_data(
    cancer,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"BESTCHG": "Best change in tumor size (%)", "BOR": "Best response"},
)
patients.plot.waterfall("BESTCHG", color="BOR", panels="TRT01P")
```

### `levels=` and `.group()`: names, order and colors

`levels` sets the order and the names, and joins values. `.group()` takes the new names:

```python
response = {
    "Response": ["CR", "PR"],
    "Stable": "SD",
    "Worse": "PD",
    "Not known": "NE",
}
stage3.plot.waterfall("BESTCHG", color="BOR", levels={"BOR": response}).group(
    "Response", color="#1b7f5a"
).group("Stable", color="lightgray").group("Worse", color="#c8553d")
```

### Labels, legend and size

```python
stage3.plot.waterfall("BESTCHG", color="BOR").x_axis(
    label="Patients with stage III"
).legend("right").layout(width=6, height=3)
```

[Shared parameters of all figures](index.md#shared-parameters)

### Errors

A subject with two values. The message says how to choose one:

```{.python .error}
stage3.plot.waterfall(scans, "PCHG", where={"MONTH": [2, 12]})
```

A variable that is not in the data:

```{.python .error}
stage3.plot.waterfall("BESTCHG", sort_by="RESPONSE")
```

An axis that would cut all bars:

```{.python .error}
stage3.plot.waterfall("BESTCHG").y_axis(limits=(20, 100))
```
