{{signature}}

## See also

| | |
|---|---|
| [`plot.spider`](spider.md) | The same patients over time, one line for each |
| [`plot.swimmer`](swimmer.md) | How long each patient was treated, and what happened |
| [`subject_data`](../subject_data.md) | Say once who the patients are |
| [Figures for cancer trials](../../guide/figures/cancer.md) | The guide to these three figures |

## Parameters

`data`
:   The table with the change. It has one row for each patient, or several if you choose one of them
    with `where=` or name the column that tells them apart with `pair=`.

    After `ts.subject_data` you can leave it out: `patients.plot.waterfall("BESTCHG")` takes the
    column from the table of the patients.

`value`
:   The column with the number that gives the height of the bar, for example the best change of the
    tumor size in percent. The highest bar stands left, the lowest right. A patient without a value
    has no bar, and a note counts these patients.

    The figure does not search for the best change. If your table has one row for each scan,
    calculate the best change first.

`color`
:   What the color of a bar means. It is always a recorded value, never the height of the bar. A bar
    of -40% is no proof of a response, because a new tumor or a second scan can change the answer.

    - A column: `color="BOR"`. It is in the table of the patients or in `data`.
    - A dictionary, if the value is in another table: `color={"data": adrs, "value": "AVALC"}`.

    The words of the dictionary:

    - `"value"`: the column with the response. This word must be there.
    - `"data"`: the table that has it.
    - `"where"`: which of its rows, as in `where=`: `{"PARAMCD": "BOR"}`.
    - `"id"`: the column with the patient, if this table calls it something else.

    Each patient can have only one value. Two different ones stop the figure, so choose with
    `"where"`. A patient without a value gets a white bar. CR, PR, SD, PD and NE have fixed colors
    and a fixed order. The legend lists the values that occur. Name all of them in `levels=` to see
    also those that nobody has. If you leave `color=` out, the groups of `by=` give the colors.

`pair`
:   Two or more bars for each patient, side by side. Name the column that says which bar is which,
    such as the month or the period: `pair="MONTH"`.

    The first bar is plain, the others have a pattern, and the legend explains it. Choose the bars
    with `where=`, and give them names and an order with `levels=`. The higher bar of a patient
    decides the place. If you leave it out, a second value of a patient stops the figure.

## Examples

A made-up cancer trial with 160 patients. `adsl` has one row for each patient. `BESTCHG` is the best
change of the tumor size in percent, and `BOR` is the best response that the doctor recorded. `adtr`
has one row for each scan, and `adrs` one row for each response.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtr = pd.read_csv("data/cancer_adtr.csv")
adrs = pd.read_csv("data/cancer_adrs.csv")
patients = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"BESTCHG": "Best change of the tumor size (%)", "BOR": "Best response"},
)
```

### `value`: one bar for each patient

The highest bar stands left. The colors are the groups of `by=`. The note below counts the patients
who have no bar.

```python
patients.plot.waterfall("BESTCHG")
```

### Without `ts.subject_data`

Any data frame works. Name the column with the patient in the call. Without groups all bars have one
color:

```python
ts.plot.waterfall(
    adsl, "BESTCHG", id="USUBJID", where={"STAGE": "III", "TRT01P": "New drug"}
)
```

The next examples use these 28 patients: stage III, on the new drug.

```python
stage3 = ts.subject_data(
    adsl,
    id="USUBJID",
    where={"STAGE": "III", "TRT01P": "New drug"},
    labels={"BESTCHG": "Best change of the tumor size (%)", "BOR": "Best response"},
)
```

### `color=`: the recorded response

The color comes from the response that the doctor recorded, never from the height of the bar. CR is
a complete response, PR a partial response, SD a stable disease, and PD a disease that got worse. NE
means that the response could not be judged. It is grey.

```python
stage3.plot.waterfall("BESTCHG", color="BOR")
```

### `color=` from another table

If the response is in another table, say where to find it. A patient without a row there gets a
white bar:

```python
stage3.plot.waterfall(
    "BESTCHG",
    color={"data": adrs, "value": "AVALC", "where": {"AVALC": ["CR", "PR"]}},
    labels={"AVALC": "Confirmed response"},
)
```

If that table calls the patient something else, add `"id"`:

```python
other = adrs.rename(columns={"USUBJID": "patient_no"})
stage3.plot.waterfall(
    "BESTCHG",
    color={"data": other, "value": "AVALC", "id": "patient_no"},
    labels={"AVALC": "Confirmed response"},
)
```

### `pair=`: two bars for each patient

Here the values come from `adtr`, with one row for each scan. `pair="MONTH"` puts the scans of a
patient side by side. The second one has a pattern:

```python
stage3.plot.waterfall(
    adtr,
    "PCHG",
    where={"MONTH": [2, 12]},
    pair="MONTH",
    levels={"MONTH": {"Month 2": 2, "Month 12": 12}},
    labels={"PCHG": "Change of the tumor size (%)"},
)
```

### `y_lines=`: lines at +20% and -30%

These lines are drawn only if you ask. Write the place first, then the text:

```python
stage3.plot.waterfall("BESTCHG", color="BOR", y_lines={20: "+20%", -30: "-30%"})
```

### `y_axis=`: the axis, and a bar that is too long

One very long bar makes all others small. `"max"` cuts it, and its real value stands above:

```python
stage3.plot.waterfall(
    "BESTCHG",
    color="BOR",
    y_axis={"max": 40, "ticks": "every 20", "label": "Change (%)"},
)
```

### `marks=`: a symbol at the end of a bar

The name that you write is the name in the legend, with the number of patients. `"where"` chooses
them:

```python
stage3.plot.waterfall(
    "BESTCHG",
    color="BOR",
    marks={
        "Treatment goes on": {"where": {"EOTSTT": "ONGOING"}, "symbol": "star"},
        "Died": {"where": {"DTHMONTH": ">0"}, "symbol": "cross", "color": "black"},
    },
)
```

| Word in `marks=` | What it says | If you leave it out |
|---|---|---|
| `"data"` | The table with the event | The table of the patients |
| `"where"` | Which rows | All rows |
| `"split"` | A column. Each of its values gets its own symbol | One symbol |
| `"symbol"` | `circle` `triangle` `down` `diamond` `square` `cross` `star` `plus` `line` `arrow` | Chosen for you |
| `"color"` | A name or `"#c8553d"` | Chosen for you |
| `"fill"` | `False` gives an empty symbol | Full, or empty if another mark looks the same |
| `"id"` | The column with the patient, if `"data"` calls it something else | The `id=` of the patients |

This figure has no axis of time, so `"day"` and `"keep"` have no meaning here.
[They work in `swimmer`](swimmer.md#marks-day-an-event-on-its-day).

### `marks=` with `"data"`, `"split"` and `"fill"`

`"data"` takes the event from another table. `"split"` gives each value of a column its own symbol:

```python
stage3.plot.waterfall(
    "BESTCHG",
    marks={
        "Confirmed": {"data": adrs, "split": "AVALC", "color": "black"},
        "ECOG 2": {"where": {"ECOG": 2}, "symbol": "circle", "fill": False},
    },
)
```

### `colors=` and `levels=`: your own colors, order and names

`levels=` gives the order and the names. `colors=` uses these names:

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

### `panels=`: a small figure for each group

```python
patients.plot.waterfall("BESTCHG", color="BOR", panels="TRT01P")
```

### `per_page=`: so many bars on each page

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

[All words that figures share](index.md#words-of-all-figures)

### When something is wrong

A patient with two values stops, because the figure would have to guess. The message says what to
do:

```{.python .error}
stage3.plot.waterfall(adtr, "PCHG", where={"MONTH": [2, 12]})
```

A response that `levels=` does not name stops too:

```{.python .error}
stage3.plot.waterfall("BESTCHG", color="BOR", levels={"BOR": ["CR", "PR"]})
```
