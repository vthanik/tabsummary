{{signature}}

## See also

| | |
|---|---|
| [`plot.spider`](spider.md) | Change from baseline, one line for each subject |
| [`plot.swimmer`](swimmer.md) | One lane for each subject, with treatment and events |
| [`subject_data`](../subject_data.md) | Define the subjects once, for many tables |
| [Tumor response in oncology trials](../../guide/figures/cancer.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject, or several if you select one with `where` or tell them
    apart with `pair`. After `ts.subject_data`, you can leave it out if the column is in the data
    frame of the subjects, for example `patients.plot.waterfall("BESTCHG")`.

`value`
:   Numeric column with the height of the bars, for example the best percent change in tumor size.
    The bars are sorted from the highest to the lowest. Subjects without a value have no bar, and a
    note counts them.

    The best change is not derived. If your data have a row for each scan, calculate it first.

`color`
:   What the color of the bars shows, usually the recorded response. It is never derived from the
    height of the bar, because a new lesion or a confirmation scan can change the response. Default:
    the groups in `by`.

    - A column of the subjects or of `data`, for example `color="BOR"`, the best response.
    - A dictionary for a value in another data frame, for example `color={"data": adrs, "value":
      "AVALC", "where": {"PARAMCD": "BOR"}}`. `"value"` is required. `"where"` selects rows, and
      `"id"` names the subject column if it differs there.

    A subject can have only one value; two raise an error. A subject without a value has a white
    bar. CR, PR, SD, PD and NE have fixed colors and a fixed order. The legend shows the values that
    occur. To include others, list them in `levels`.

`pair`
:   Column that tells the bars of a subject apart, such as the visit or the period, for example
    `pair="MONTH"`. They are drawn side by side; the first is plain, the others are hatched. Select
    the bars with `where`, and set their order and names in `levels`. The higher bar determines the
    position of the subject. A subject with one of two values has one bar and a gap. Without `pair`, a second value of a subject raises an error.

## Examples

The data come from a simulated cancer trial with 160 subjects. `adsl` has one row for each
subject: `BESTCHG` is the best percent change of the tumor size, and `BOR` the best response
recorded by the investigator. `adtr` has one row for each scan, and `adrs` one row for each
response.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtr = pd.read_csv("data/cancer_adtr.csv")
adrs = pd.read_csv("data/cancer_adrs.csv")
patients = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"BESTCHG": "Best change in tumor size (%)", "BOR": "Best response"},
)
```

### `value`: one bar for each subject

The bars are sorted from the largest increase to the largest decrease. The colors show the
groups of `by`. The note states how many subjects have no bar.

```python
patients.plot.waterfall("BESTCHG")
```

### Without `ts.subject_data`

Any data frame works. Set `id` to the column that identifies the subject. Without groups, all
bars have the same color:

```python
ts.plot.waterfall(
    adsl, "BESTCHG", id="USUBJID", where={"STAGE": "III", "TRT01P": "New drug"}
)
```

The next examples use a subset of 28 subjects: stage III, on the new drug.

```python
stage3 = ts.subject_data(
    adsl,
    id="USUBJID",
    where={"STAGE": "III", "TRT01P": "New drug"},
    labels={"BESTCHG": "Best change in tumor size (%)", "BOR": "Best response"},
)
```

### `color=`: the recorded response

The color shows the recorded response, not the height of the bar. CR is a complete response, PR
a partial response, SD stable disease, PD progressive disease, and NE not evaluable, shown in
gray.

```python
stage3.plot.waterfall("BESTCHG", color="BOR")
```

### `color=` from another table

If the response is in another data frame, pass the data frame and the column. A subject without
a row there has a white bar:

```python
stage3.plot.waterfall(
    "BESTCHG",
    color={"data": adrs, "value": "AVALC", "where": {"AVALC": ["CR", "PR"]}},
    labels={"AVALC": "Confirmed response"},
)
```

If the subject column has another name there, add `"id"`:

```python
other = adrs.rename(columns={"USUBJID": "patient_no"})
stage3.plot.waterfall(
    "BESTCHG",
    color={"data": other, "value": "AVALC", "id": "patient_no"},
    labels={"AVALC": "Confirmed response"},
)
```

### `pair=`: two bars for each subject

The values here come from `adtr`, with one row for each scan. `pair="MONTH"` places the scans of
a subject side by side. The second one has a pattern:

```python
stage3.plot.waterfall(
    adtr,
    "PCHG",
    where={"MONTH": [2, 12]},
    pair="MONTH",
    levels={"MONTH": {"Month 2": 2, "Month 12": 12}},
    labels={"PCHG": "Change in tumor size (%)"},
)
```

### `y_lines=`: lines at +20% and -30%

By default, no lines are drawn. The keys of the dictionary are the positions, the values are the
labels:

```python
stage3.plot.waterfall("BESTCHG", color="BOR", y_lines={20: "+20%", -30: "-30%"})
```

### `y_axis=`: limit the axis

One very long bar makes the others small. `"max"` cuts the bar, and its value is written above
it:

```python
stage3.plot.waterfall(
    "BESTCHG",
    color="BOR",
    y_axis={"max": 40, "ticks": "every 20", "label": "Change (%)"},
)
```

### `marks=`: a symbol at the end of a bar

The key of the dictionary is the name in the legend, with the number of subjects. `"where"`
selects them:

```python
stage3.plot.waterfall(
    "BESTCHG",
    color="BOR",
    marks={
        "Treatment ongoing": {"where": {"EOTSTT": "ONGOING"}, "symbol": "star"},
        "Died": {"where": {"DTHMONTH": ">0"}, "symbol": "cross", "color": "black"},
    },
)
```

| Key in `marks` | Description | Default |
|---|---|---|
| `"data"` | Data frame with the event | The data frame of the subjects |
| `"where"` | Rows to use | All rows |
| `"split"` | Column whose values have their own symbols | One symbol |
| `"symbol"` | `circle` `triangle` `down` `diamond` `square` `cross` `star` `plus` `line` `arrow` | Automatic |
| `"color"` | Name or code such as `"#c8553d"` | Automatic |
| `"fill"` | `False` for an open symbol | Filled, or open if another mark looks the same |
| `"id"` | Subject column, if it has another name in `"data"` | The value of `id` |

This figure has no time axis, so `"day"` and `"keep"` do not apply. They are described in
[`swimmer`](swimmer.md#marks-day-an-event-on-its-day).

### `marks=` with `"data"`, `"split"` and `"fill"`

`"data"` takes the event from another data frame. `"split"` shows each value of a column with
its own symbol:

```python
stage3.plot.waterfall(
    "BESTCHG",
    marks={
        "Confirmed": {"data": adrs, "split": "AVALC", "color": "black"},
        "ECOG 2": {"where": {"ECOG": 2}, "symbol": "circle", "fill": False},
    },
)
```

### `colors=` and `levels=`: colors, order and names

`levels` sets the order and the names. `colors` uses the new names. It needs `color` or the groups
in `by`:

```python
stage3.plot.waterfall(
    "BESTCHG",
    color="BOR",
    levels={
        "BOR": {
            "Response": ["CR", "PR"],
            "Stable": "SD",
            "Worse": "PD",
            "Not known": "NE",
        }
    },
    colors={"Response": "#1b7f5a", "Stable": "#d9d9d9", "Worse": "#c8553d"},
)
```

### `panels=`: one panel for each group

```python
patients.plot.waterfall("BESTCHG", color="BOR", panels="TRT01P")
```

### `per_page=`: several pages

```python
stage3.plot.waterfall("BESTCHG", color="BOR", per_page=14)
```

### `x_axis=`, `legend=`, `size=`

```python
stage3.plot.waterfall(
    "BESTCHG",
    color="BOR",
    x_axis={"label": "Patients with stage III"},
    legend="right",
    size=(6, 3),
)
```

[Shared parameters of all figures](index.md#shared-parameters)

### Errors

A subject with two values. The message shows how to select one:

```{.python .error}
stage3.plot.waterfall(adtr, "PCHG", where={"MONTH": [2, 12]})
```

A response that is missing in `levels`:

```{.python .error}
stage3.plot.waterfall("BESTCHG", color="BOR", levels={"BOR": ["CR", "PR"]})
```
