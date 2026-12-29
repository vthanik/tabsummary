{{signature}}

## See also

| | |
|---|---|
| [`plot.means`](means.md) | The mean of each group, with bars for its interval |
| [`plot.spider`](spider.md) | The same for a change from the start, for cancer trials |
| [`plot.profile`](profile.md) | One patient, with values and events |
| [Values over time](../../guide/figures/over-time.md) | The guide to these figures |

## Parameters

`data`
:   The table with one row for each patient and visit. Two values of a patient at the same visit
    stop the figure. Choose one with `where=`, or make a small figure for each measurement with
    `panels=`.

`value`
:   The column with the numbers. They are drawn as they are: the figure does not calculate a change.

`time`
:   The column with the visit.

    - Text, such as `"Week 8"`: the visits stand at equal distances. Put them in order with
      `levels=`.
    - Numbers, such as the day or the week: the distances on the axis are true.

    The real day of each patient is possible here, if you do not use `stats=`.

`highlight`
:   The patients that you want to talk about. Their lines are strong and have the id at the end. All
    others are grey.

    - A list of ids: `highlight=[24, 35]`.
    - One id: `highlight=24`.

    Write each id as it is in your data. If you leave it out, all lines are the same.

`stats`
:   A thick line on top for the middle of each group. The thin lines get lighter, so that you see
    both.

    - `"mean"`: the mean at each visit.
    - `"median"`: the value in the middle. A few very high values hardly move it.
    - `"geometric mean"`: for values above 0 with a few very high ones, often together with a log
      axis. At a visit with a value of 0 or below in a group, the group gets none, and a note says
      so.

    If you leave it out, there is no thick line. The thick line has no bars. For bars use
    [`ts.plot.means`](means.md).

    At each visit only the patients with a value count. If the ill patients leave early, the thick
    line can rise although no patient gets better.

`apart`
:   Visits that are not a step in time, such as the highest value of each patient. They stand at the
    right, behind a dotted line. The lines stop before them, and each value there is a point.

    - One visit: `apart="Highest"`.
    - Several: `apart=["Lowest", "Highest"]`.
    - A dictionary gives a new name. Your text stands first, the value in your data second:
      `apart={"Highest value": "Highest"}`.

    Write the names as `levels=` gives them. At least one visit must stay on the axis.

## Examples

`chicks` has the weights of 50 chicks on four diets, from day 0 to day 21. The other data are from a
public CDISC study: `adsl` has one row for each patient, `adlb` the laboratory values at each visit.

```python
import pandas as pd
import tabular_summary as ts

chicks = pd.read_csv("data/chicks.csv")
adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
names = {"weight": "Weight (g)", "day": "Day", "diet": "Diet"}
```

### `value` and `time`: one line for each person or animal

`day` is a number, so the distances on the axis are true:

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

### `highlight=`: a few that you want to talk about

Write their ids. Their lines are strong and have a name. The others are grey:

```python
ts.plot.lines(
    chicks, "weight", time="day", id="chick", highlight=[24, 35], labels=names
)
```

### `stats=`: the middle of each group as a thick line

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

`"median"`, the value in the middle. One very heavy chick hardly moves it:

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

`"geometric mean"`, for values above 0 with a few very high ones. It goes well with a log axis:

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

### `panels=`: a small figure for each group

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

`panels=` can also be the subject itself. Then each one has its own figure:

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

### Laboratory values of patients

With `ts.subject_data` the patients and their groups are known. Text such as "Week 8" stands at
equal distances, and `levels=` gives the order. These are the patients who had a high ALT, a liver
value:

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

### `apart=`: visits that stand alone

"Highest" is the highest value of each patient, whenever that was. It is not a step after Week 24,
so it stands behind a line:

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

A list names several visits:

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

### `numbers_below=`: numbers under the axis

`"n"` counts the values at each visit. A list gives several rows, as in
[`means`](means.md#numbers_below-rows-of-numbers-under-the-axis):

```python
few.plot.lines(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "ALT"},
    levels={"AVISIT": ["Baseline", "Week 8", "Week 16", "Week 24"]},
    numbers_below=["n", "median"],
)
```

### `line_types=`, `symbols=` and `colors=`: how the groups look

Write a dictionary for some groups, or one word for all:

```python
few.plot.lines(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "ALT"},
    levels={"AVISIT": ["Baseline", "Week 8", "Week 16", "Week 24"]},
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

[All words that figures share](index.md#words-of-all-figures)

### When something is wrong

Here the thick line has no bars, so `stats=` takes only the middle:

```{.python .error}
ts.plot.lines(chicks, "weight", time="day", id="chick", stats="mean (sd)")
```

An id that is not in your data stops, and the message shows the nearest one:

```{.python .error}
ts.plot.lines(chicks, "weight", time="day", id="chick", highlight=[240])
```
