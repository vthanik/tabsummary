{{signature}}

## See also

| | |
|---|---|
| [`plot.means`](means.md) | Means over time for all other values |
| [`plot.lines`](lines.md) | One line for each person |
| [`plot.dose_response`](dose_response.md) | Does a higher dose do more? |
| [Values over time](../../guide/figures/over-time.md) | The guide to these figures |

## Parameters

`data`
:   The table with one row for each patient and time. If it has several drugs, or blood and urine,
    choose one with `where=`.

`value`
:   The column with the concentration, as numbers. A text such as `<BLQ` is not a number. Leave such
    a cell empty in this column and use `below_where=`.

`time`
:   The column with the time after the dose. Use the planned time, such as 0.5, 1 and 2 hours. The
    real time of the blood sample is different for each patient, and no mean is possible.

`stats`
:   What the point is, and what the vertical bar through it means. Write the middle first, then the
    bar in brackets.

    - `"mean (sd)"`: the mean and one standard deviation up and down. It shows how much the patients
      differ. This is what you get if you leave `stats=` out.
    - `"mean (se)"`: one standard error up and down. It shows how exactly the mean is known.
    - `"mean (ci)"`: the mean and its confidence interval.
    - `"geometric mean (ci)"`: the usual middle for a drug in the blood. One very high value moves
      it less. It needs values above 0, so think about `below=`. At a time with a value of 0 in
      a group, this group gets no point, and a note says so.
    - `"median (q1, q3)"`: the value in the middle, and the range of the middle half of the
      patients.
    - `"mean"`, `"median"` or `"geometric mean"` alone: no bar.

    A bar that would go down to 0 or below has no end on the log axis. A note counts these bars.

`limit`
:   The lowest value that the laboratory can measure, as a number in the unit of your data:
    `limit=0.5`. Every value below it is treated as `below=` says. On the log axis a line shows the
    limit.

    If you leave it out, all numbers count as they are.

`below`
:   What a value below the limit counts. There is no default, because this choice changes the means.
    If there are such values and you say nothing, the figure stops.

    - `"zero"`: it counts as 0. The mean gets lower, and a geometric mean is not possible.
    - `"half"`: it counts as half of the limit.
    - `"limit"`: it counts as the limit. The mean gets higher.
    - `"leave out"`: it does not count. Then only the patients with a higher value make the mean, so
      it is too high when many are below.

    The plan of your study says which one to take. A note below the figure says how many values this
    was. `"half"` and `"limit"` need `limit=`.

`below_where`
:   Which rows are below the limit, if the data say it with a text and not with a number:
    `below_where={"AVALC": "<BLQ"}`. The column stands first, then the text. You also need `below=`.
    With `limit=` too, both rules count.

`scale`
:   Which axis the concentration gets.

    - `"both"`: two figures side by side, the normal axis left and the log axis right.
    - `"linear"`: only the normal axis. It shows the peak.
    - `"log"`: only the log axis. There 1, 10 and 100 have equal distances. A straight line down
      means that the same share of the drug leaves the blood in each hour.

    `panels=` needs `"linear"` or `"log"`. A mean of 0 has no place on a log axis, and a note says
    so.

`confidence`
:   How sure the intervals are, as a number between 0 and 1. `0.9` gives a 90% interval. It has an
    effect only with `(ci)` in `stats=`.

## Examples

`adpc` has the amount of the drug in the blood of each patient, from 0 to 16 hours after the dose.
It is from a public CDISC study, but the values of the high dose are [partly made
up](../../data.md). Before the dose there is nothing to measure. Then the text in `AVALC` says
`<BLQ`, below the limit of the laboratory. `patients` are the 168 patients on one of the two doses.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adpc = pd.read_csv("data/adpc.csv")
patients = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y", "TRT01A": ["Low Dose", "High Dose"]},
    levels={"TRT01A": ["Low Dose", "High Dose"]},
    labels={"HOUR": "Hours after the dose", "AVAL": "Concentration (ug/mL)"},
)
```

### `value` and `time`: a normal axis and a log axis

The normal axis shows the peak. The log axis shows how fast the drug leaves the blood. The bars are
the mean and one standard deviation up and down. A mean of 0 has no place on a log axis, and the
note says so:

```python
patients.plot.concentration(adpc, "AVAL", time="HOUR")
```

### `scale=`: only one of the two axes

`"both"` is the default. `"linear"` is the normal axis alone:

```python
patients.plot.concentration(adpc, "AVAL", time="HOUR", scale="linear")
```

`"log"` is the log axis alone:

```python
patients.plot.concentration(adpc, "AVAL", time="HOUR", scale="log")
```

### Without `ts.subject_data`

Any data frame works. Then name the columns with the patient and the dose in the call:

```python
with_dose = adpc.merge(adsl[["USUBJID", "TRT01A"]])
ts.plot.concentration(with_dose, "AVAL", time="HOUR", id="USUBJID", by="TRT01A")
```

### `limit=` and `below=`: values that are too low to measure

`limit=` is the lowest value that the laboratory can measure. A line shows it on the log axis.
`below=` says what a lower value counts. This changes the means, so you must choose. To make the
difference easy to see, the next figures take 0.2 as the limit. At hour 16 all patients on the low
dose are below it.

`"zero"`: it counts as 0. The mean at hour 16 is then 0 and has no place on a log axis:

```python
low = {"time": "HOUR", "limit": 0.2, "scale": "log"}
patients.plot.concentration(adpc, "AVAL", **low, below="zero")
```

`"half"`: it counts as half of the limit, here 0.1:

```python
patients.plot.concentration(adpc, "AVAL", **low, below="half")
```

`"limit"`: it counts as the limit, here 0.2:

```python
patients.plot.concentration(adpc, "AVAL", **low, below="limit")
```

`"leave out"`: it does not count. The mean comes only from the patients with a higher value, and at
hour 16 the low dose has none:

```python
patients.plot.concentration(adpc, "AVAL", **low, below="leave out")
```

### `below_where=`: the data say it with a text

Many tables have no number for such a value, only a text. Say which rows these are:

```python
no_zero = adpc.assign(AVAL=adpc["AVAL"].where(adpc["AVALC"] != "<BLQ"))
patients.plot.concentration(
    no_zero,
    "AVAL",
    time="HOUR",
    limit=0.01,
    below="half",
    below_where={"AVALC": "<BLQ"},
)
```

### `stats=`: what the point and its bar mean

In `adpc` all patients of one dose have nearly the same values, so the bars are very short. This
small study is made up, and its bars are easier to see. Without `stats=` you get `"mean (sd)"`:

```python
drug = pd.DataFrame({
    "patient": [1, 2, 3, 4, 5, 6, 7, 8],
    "dose": ["50 mg"] * 4 + ["100 mg"] * 4,
    "1": [7.9, 11.8, 5.4, 8.5, 16.5, 21.6, 11.8, 17.2],
    "2": [10.2, 14.1, 7.5, 11.3, 21.4, 26.9, 16.6, 22.7],
    "4": [7.6, 9.8, 5.1, 8.0, 15.9, 19.3, 12.2, 16.8],
    "8": [3.1, 4.6, 2.2, 3.3, 6.6, 9.0, 4.7, 7.1],
    "12": [1.3, 2.1, 0.8, 1.4, 2.9, 4.1, 1.9, 3.0],
}).melt(["patient", "dose"], var_name="hour", value_name="level")
drug["hour"] = drug["hour"].astype(int)
study = {
    "value": "level",
    "time": "hour",
    "id": "patient",
    "by": "dose",
    "levels": {"dose": ["50 mg", "100 mg"]},
    "labels": {"hour": "Hours after the dose", "level": "Concentration (ng/mL)"},
}
ts.plot.concentration(drug, **study)
```

`"mean (se)"`: the standard error says how exactly the mean is known.

```python
ts.plot.concentration(drug, **study, stats="mean (se)")
```

`"geometric mean (ci)"`: the usual middle for a drug in the blood, with its 95% confidence interval.
One very high value moves it less.

```python
ts.plot.concentration(drug, **study, stats="geometric mean (ci)")
```

`"median (q1, q3)"`: the value in the middle. About half of the patients lie inside the bar.

```python
ts.plot.concentration(drug, **study, stats="median (q1, q3)")
```

`"mean"`: no bars.

```python
ts.plot.concentration(drug, **study, stats="mean")
```

A geometric mean needs values above 0. In `adpc` all values before the dose are 0. So there is no
point at hour 0, and the note says why:

```python
patients.plot.concentration(adpc, "AVAL", time="HOUR", stats="geometric mean")
```

### `confidence=`: 90% instead of 95%

It changes the intervals of `"geometric mean (ci)"` and `"mean (ci)"`:

```python
ts.plot.concentration(
    drug, **study, stats="geometric mean (ci)", confidence=0.9, scale="log"
)
```

### `numbers_below=`: how many patients at each time?

```python
patients.plot.concentration(
    adpc, "AVAL", time="HOUR", scale="linear", numbers_below="n"
)
```

### `panels=`: a small figure for each group

Choose one axis with `scale=`, because two for each group would be too small:

```python
patients.plot.concentration(adpc, "AVAL", time="HOUR", scale="log", panels="TRT01A")
```

### `line_types=`, `symbols=` and `colors=`: how the groups look

Write a dictionary for some groups, or one word for all:

```python
patients.plot.concentration(
    adpc,
    "AVAL",
    time="HOUR",
    line_types="solid",
    symbols={"Low Dose": "circle", "High Dose": "triangle"},
    colors={"Low Dose": "#86AEDD", "High Dose": "#1D4E9E"},
)
```

### `x_axis=` and `y_axis=`: the axes

```python
patients.plot.concentration(
    adpc,
    "AVAL",
    time="HOUR",
    x_axis={"ticks": "every 4", "label": "Hours"},
    y_axis={"label": "ug/mL, mean (SD)"},
)
```

[All words that figures share](index.md#words-of-all-figures)

### When something is wrong

The figure never chooses for you what a value below the limit counts:

```{.python .error}
patients.plot.concentration(adpc, "AVAL", time="HOUR", limit=0.2)
```

Two axes for each small figure would be too small:

```{.python .error}
patients.plot.concentration(adpc, "AVAL", time="HOUR", panels="TRT01A")
```
