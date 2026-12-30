{{signature}}

## See also

| | |
|---|---|
| [`plot.means`](means.md) | Mean of each group over time |
| [`plot.spider`](spider.md) | Change from baseline, one line for each subject |
| [`plot.profile`](profile.md) | Values, doses and events of one subject |
| [Values over time](../../guide/figures/over-time.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject and visit. Two values of a subject at the same visit
    raise an error. Select one with `where`, or use `panels` for one panel for each measurement.

`value`
:   Numeric column to draw. A change from baseline is not calculated.

`time`
:   Column with the visit.

    - Names with a time, such as `"Baseline"` and `"Week 8"`: drawn to scale, in the order of
      `levels`. If a visit in the middle has no time, all visits are equally spaced.
    - Other names, such as `"Visit 2"`: equally spaced.
    - Numbers, such as the day or the week: drawn to scale. The actual day of each subject is
      possible, unless you use `stats`.
    - Dates: drawn to scale on a [calendar axis](../../guide/figures.md#dates-on-an-axis).

    `x_axis={"scale": "steps"}` spaces all visits equally.
    [Order and distance of the visits](means.md#time-the-order-and-the-distance-of-the-visits).

`highlight`
:   Subjects to emphasize, with their ids as in the data, for example `highlight=[24, 35]`, or a
    single id. Their lines are bold and labeled, all others are gray.

`stats`
:   Summary of each group, drawn as a thick line over the individual lines. Default: none.

    - `"mean"`: mean at each visit.
    - `"median"`: median at each visit, not sensitive to extreme values.
    - `"geometric mean"`: for positive, skewed values. A group with a value of 0 or below has none
      at that visit, and a note says so.

    Each visit includes only the subjects with a value, so the line can change because subjects drop
    out. For error bars, use [`ts.plot.means`](means.md).

`apart`
:   Visits that are not a point in time, such as the last value of each subject. They are placed at
    the right, separated by a line, and not connected to the other visits. At least one visit must
    remain on the axis.

    - One visit, for example `apart="Highest"`, or a list of visits, for example `["Lowest",
      "Highest"]`.
    - A dictionary to rename a visit, for example `apart={"Highest value": "Highest"}`. The new name
      comes first.

    Use the names as set in `levels`.

`scale`
:   Scale of the value axis.

    - `"linear"`: the default.
    - `"log"`: logarithmic, for positive values. A note gives the number of values of 0 or below.
    - `"both"`: a plot with a linear axis and one with a log axis, side by side. Not with `panels`.

## Examples

`chicks` contains the weights of 50 chicks on four diets, from day 0 to day 21. The other data
come from a public CDISC study: `adsl` has one row for each subject, and `adlb` contains the
laboratory values and `adqs` a cognitive score at each visit.

```python
import pandas as pd
import tabsummary as ts

chicks = pd.read_csv("data/chicks.csv")
adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
adqs = pd.read_csv("data/adqs.csv")
names = {"weight": "Weight (g)", "day": "Day", "diet": "Diet"}
```

### `value` and `time`: one line for each subject

`day` is a number, so the axis is a true time scale:

```python
ts.plot.lines(chicks, value="weight", time="day", id="chick", labels=names)
```

### `by=`: a color for each group

```python
two = {"diet": ["Diet 1", "Diet 3"]}
ts.plot.lines(
    chicks, "weight", time="day", id="chick", by="diet", where=two, labels=names
)
```

### `highlight=`: emphasize subjects

Pass the IDs. The highlighted lines are strong and labeled, and the others are gray:

```python
ts.plot.lines(
    chicks, "weight", time="day", id="chick", highlight=[24, 35], labels=names
)
```

### `stats=`: add the mean of each group

`"mean"`:

```python
ts.plot.lines(
    chicks,
    "weight",
    time="day",
    id="chick",
    by="diet",
    where=two,
    stats="mean",
    labels=names,
)
```

`"median"` is hardly affected by single extreme values:

```python
ts.plot.lines(
    chicks,
    "weight",
    time="day",
    id="chick",
    where={"diet": "Diet 1"},
    stats="median",
    labels=names,
)
```

`"geometric mean"` suits skewed positive values, usually on a log axis:

```python
ts.plot.lines(
    chicks,
    "weight",
    time="day",
    id="chick",
    where={"diet": "Diet 1"},
    stats="geometric mean",
    y_axis={"scale": "log"},
    labels=names,
)
```

### `panels=`: one panel for each group

```python
ts.plot.lines(
    chicks,
    "weight",
    time="day",
    id="chick",
    panels="diet",
    stats="mean",
    labels=names,
)
```

`panels` can also be the subject column, for one panel for each subject:

```python
ts.plot.lines(
    chicks,
    "weight",
    time="day",
    id="chick",
    where={"chick": [21, 24, 35]},
    panels="chick",
    labels=names,
)
```

### Laboratory values

With `ts.subject_data`, the subjects and their groups are known. Names such as `Week 8` contain a
time, so the visits are drawn to scale. `levels` sets their order. These are the subjects with a high
ALT, a liver enzyme:

```python
high = adlb[(adlb["PARAMCD"] == "ALT") & (adlb["AVAL"] > 50)]["USUBJID"]
few = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"USUBJID": list(high)},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AVISIT": "Visit", "AVAL": "ALT (U/L)"},
)
few.plot.lines(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "ALT"},
    levels={"AVISIT": ["Baseline", "Week 8", "Week 16", "Week 24"]},
)
```

The other tests of the same subjects, with a panel for each test:

```python
few.plot.lines(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": ["BILI", "CREAT", "K"]},
    panels="PARAM",
    labels={"AVAL": "Value"},
)
```

### `apart=`: separate visits

This example adds a visit with the name `Highest`: the highest value of each subject at any visit. It
does not follow week 24 in time, so it is separated by a line:

```python
alt = adlb[adlb["PARAMCD"] == "ALT"]
highest = alt.groupby("USUBJID", as_index=False)["AVAL"].max()
with_highest = pd.concat([alt, highest.assign(AVISIT="Highest")])
few.plot.lines(
    with_highest,
    "AVAL",
    time="AVISIT",
    levels={"AVISIT": ["Baseline", "Week 8", "Week 16", "Week 24", "Highest"]},
    apart="Highest",
)
```

A list separates several visits:

```python
lowest = alt.groupby("USUBJID", as_index=False)["AVAL"].min()
few.plot.lines(
    pd.concat([with_highest, lowest.assign(AVISIT="Lowest")]),
    "AVAL",
    time="AVISIT",
    levels={"AVISIT": ["Baseline", "Week 8", "Week 16", "Lowest", "Highest"]},
    apart=["Lowest", "Highest"],
)
```

### `scale=`: linear and log scale

`"both"` draws the same lines twice. The log axis shows the small values better:

```python
ts.plot.lines(
    chicks,
    "weight",
    time="day",
    id="chick",
    by="diet",
    where=two,
    scale="both",
    labels=names,
)
```

`"log"` draws only the log axis, also with `panels`:

```python
ts.plot.lines(
    chicks,
    "weight",
    time="day",
    id="chick",
    panels="diet",
    scale="log",
    labels=names,
)
```

### `numbers_below=`: numbers below the axis

`"n"` is the number of values at each visit. A list shows several rows, as in
[`means`](means.md#numbers_below-numbers-below-the-axis):

```python
few.plot.lines(
    adqs,
    "AVAL",
    time="AVISIT",
    numbers_below=["n", "median"],
    labels={"AVAL": "ADAS-Cog (11)"},
)
```

### `line_types=`, `symbols=` and `colors=`: the style of the groups

A dictionary applies to some groups, a string to all:

```python
few.plot.lines(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "BILI"},
    labels={"AVAL": "Bilirubin (umol/L)"},
    line_types={"Placebo": "dotted", "High Dose": "solid"},
    symbols="circle",
    colors={"Placebo": "#8A8F98", "High Dose": "#C8372D"},
)
```

### `x_axis=`, `y_axis=`, `x_lines=`, `y_lines=`

```python
ts.plot.lines(
    chicks,
    "weight",
    time="day",
    id="chick",
    where={"diet": "Diet 4"},
    x_axis={"label": "Day of life", "ticks": "every 7"},
    y_axis={"label": "Weight (g)", "min": 0, "max": 350, "ticks": "every 50"},
    x_lines={14: "Two weeks"},
    y_lines={200: "Goal"},
)
```

### `texts=`: the legend without the number of subjects

An empty text removes `(N = 20)` behind each group:

```python
ts.plot.lines(
    chicks,
    "weight",
    time="day",
    id="chick",
    by="diet",
    where=two,
    texts={"N = {n}": ""},
    labels=names,
)
```

[Shared parameters of all figures](index.md#shared-parameters)

### Errors

The thick line has no bars, so `stats` accepts only the mean, the median or the geometric mean:

```{.python .error}
ts.plot.lines(chicks, "weight", time="day", id="chick", stats="mean (sd)")
```

Two axes for each panel would be too small:

```{.python .error}
ts.plot.lines(chicks, "weight", time="day", id="chick", scale="both", panels="diet")
```

An ID that is not in your data. The message suggests the closest one:

```{.python .error}
ts.plot.lines(chicks, "weight", time="day", id="chick", highlight=[240])
```
