{{signature}}

## See also

| | |
|---|---|
| [`plot.means`](means.md) | Mean of each group over time |
| [`plot.histogram`](histogram.md) | Distribution of a numeric column |
| [`over_time`](../over_time.md) | Statistics at each visit |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Counts and distributions](../../guide/figures/counts.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject or, with `time`, one row for each subject and visit.

`value`
:   Numeric column, for example `"AVAL"`, the measured value, or `"AGE"`. The box shows the quartiles
    and the median. A group with fewer than 5 values is drawn as points instead of a box.

`time`
:   Column with the visits: `time="AVISIT"`. Each visit then has a box for each group. Default: one
    box for each group.

    - Names with a time, such as `"Baseline"` and `"Week 8"`: drawn to scale, in the order of
      `levels`. If a visit in the middle has no time, all visits are equally spaced.
    - Other names, such as `"Visit 2"`: equally spaced.
    - Numbers, such as the week: drawn to scale.
    - Dates: drawn to scale on a [calendar axis](../../guide/figures.md#dates-on-an-axis).

    `x_axis={"scale": "steps"}` spaces all visits equally.
    [Order and distance of the visits](means.md#time-the-order-and-the-distance-of-the-visits).

`whiskers`
:   End of the whiskers.

    - `"1.5 iqr"`: the last value within 1.5 times the interquartile range from the box. Values
      beyond are outliers.
    - `"min, max"`: the smallest and the largest value.
    - `"p5, p95"`: the 5th and the 95th percentile, for large groups with many outliers.

`points`
:   Individual values to draw.

    - `"outliers"`: values beyond the whiskers.
    - `"all"`: every value, for small groups.
    - `False`: none. A note counts the values that are not shown.

`mean`
:   If `True`, marks the mean with a diamond.

`notches`
:   If `True`, draws a notch around the median. If the notches of two boxes do not overlap, the
    medians probably differ. This is a visual guide, not a test. In small groups the notch can be
    longer than the box.

`beside`
:   If `True`, the groups have columns beside each other in `numbers_below`, each below its box,
    with one row for each statistic. Default: one row for each group. Requires `time`: without visits,
    the numbers stand below each box already.

`apart`
:   Visits that are not a point in time, such as the last value of each subject. They are placed at
    the right, separated by a line, and not connected to the other visits. At least one visit must
    remain on the axis. Requires `time`.

    - One visit, for example `apart="Last value"`.
    - A list of visits, for example `apart=["End of treatment", "Follow-up"]`.
    - A dictionary to rename, for example `apart={"End": "End of treatment"}`. The new name comes first.

## Examples

The data come from a public CDISC study, except the ECG data, which are simulated. `adsl` has one row for each
subject. The others have one row for each subject, test and visit: `adlb` five laboratory tests, `advs` the
vital signs, `adeg` the QTcF interval of the ECG, and `adqs` a cognitive score.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
advs = pd.read_csv("data/advs.csv")
adeg = pd.read_csv("data/adeg.csv")
adqs = pd.read_csv("data/adqs.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={
        "TRT01A": "Treatment",
        "AGE": "Age (years)",
        "AVAL": "Value",
        "AVISIT": "Visit",
    },
)
```

### One box for each group

The box contains the middle half of the values, from the first to the third quartile. The line
is the median, and the diamond the mean. `value` is the second parameter, so its name can be
left out, as in the next examples.

```python
safety.plot.boxplot(value="AGE")
```

### `time=`: a box at each visit

`panels` names the column with the tests, so each test gets a panel. The numbers of subjects are shown below.

```python
safety.plot.boxplot(advs, "AVAL", time="AVISIT", panels="PARAM")
```

`where` selects one test:

```python
safety.plot.boxplot(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "CA"},
    labels={"AVAL": "Calcium (mmol/L)"},
)
```

If the data hold only one test, neither is needed:

```python
safety.plot.boxplot(adeg, "AVAL", time="AVISIT", labels={"AVAL": "QTcF (ms)"})
```

### `y_axis=`: a log axis

A few high values make the boxes small. On a log axis, they are easier to read:

```python
alt = {"where": {"PARAMCD": "ALT"}, "labels": {"AVAL": "ALT (U/L)"}}
safety.plot.boxplot(adlb, "AVAL", time="AVISIT", **alt, y_axis={"scale": "log"})
```

### `whiskers=`: choose the whiskers

The default is `"1.5 iqr"`. The whiskers end at the last value within 1.5 times the length of
the box. With `"min, max"`, they extend to the lowest and highest value:

```python
safety.plot.boxplot(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "BILI"},
    whiskers="min, max",
    y_axis={"scale": "log"},
    labels={"AVAL": "Bilirubin (umol/L)"},
)
```

With `"p5, p95"`, they end at the 5th and 95th percentile:

```python
safety.plot.boxplot(
    adlb,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "CREAT"},
    whiskers="p5, p95",
    labels={"AVAL": "Creatinine (umol/L)"},
)
```

### `points=`: choose the points

The default is `"outliers"`, the values beyond the whiskers. `"all"` shows every value:

```python
safety.plot.boxplot("AGE", points="all")
```

`False` shows no points. A note states how many values are not shown.

```python
safety.plot.boxplot(
    adqs, "AVAL", time="AVISIT", points=False, labels={"AVAL": "ADAS-Cog (11)"}
)
```

### `mean=False`: remove the mean

```python
safety.plot.boxplot("AGE", mean=False)
```

### `notches=True`: show notches

If the notches of two boxes do not overlap, the medians probably differ.

```python
liver = pd.read_csv("data/liver.csv")
ts.plot.boxplot(
    liver,
    "albumin",
    by="stage",
    notches=True,
    labels={"albumin": "Albumin (g/dL)", "stage": "Disease stage"},
)
```

### `apart=`: separate a visit

Many trials show the last value of each subject next to the visits. First, create rows for it.
`apart` separates them by a line.

```python
later = adlb[adlb["AVISITN"] > 1].sort_values("AVISITN")
last = later.drop_duplicates(["USUBJID", "PARAMCD"], keep="last")
both = pd.concat([adlb, last.assign(AVISIT="Last value")])
safety.plot.boxplot(
    both,
    "AVAL",
    time="AVISIT",
    **alt,
    apart="Last value",
    y_axis={"scale": "log"},
)
```

### `numbers_below=False`: remove the numbers

```python
safety.plot.boxplot(
    adeg,
    "CHG",
    time="AVISIT",
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
    numbers_below=False,
    labels={"CHG": "Change in QTcF (ms)"},
)
```

### `numbers_below=` with `beside=True`: statistics below each box

Each group has a column directly below its box, so many statistics need little space:

```python
safety.plot.boxplot(
    advs,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    x_axis={"scale": "steps"},
    labels={"AVAL": "Systolic blood pressure (mmHg)"},
    numbers_below=["n", "mean", "sd", "min", "median", "max"],
    beside=True,
)
```

### `y_axis=` with a `"max"`: count the values beyond the axis

If a few extreme values make the boxes too small, set the end of the axis. The number of values
beyond it is printed above each box:

```python
safety.plot.boxplot(adlb, "AVAL", time="AVISIT", **alt, y_axis={"max": 60})
```

### `marks=`: highlight values

`"where"` selects the values, here those of more than 60 U/L. The legend gives the number of
subjects. Other keys: `"symbol"`, `"color"`, `"fill"` and `"text"`, a column to print beside the
symbol.

```python
safety.plot.boxplot(
    adlb,
    "AVAL",
    time="AVISIT",
    **alt,
    marks={"More than 60 U/L": {"where": {"AVAL": ">60"}, "color": "red"}},
)
```

### `symbols=`: the symbol of the individual values

```python
safety.plot.boxplot(
    "AGE",
    points="all",
    symbols={"Low Dose": "triangle", "High Dose": "open square"},
)
```

### `panels=`: one panel for each value

```python
safety.plot.boxplot("AGE", panels="SEX", levels={"SEX": {"Women": "F", "Men": "M"}})
```

Every laboratory test at one visit. Each panel has its own scale:

```python
safety.plot.boxplot(adlb, "AVAL", where={"AVISIT": "Week 24"}, panels="PARAM")
```

### Errors

The data have several visits, so a subject has several values. Set the visits with `time`, or
select one visit:

```{.python .error}
safety.plot.boxplot(adlb, "AVAL", **alt)
```

A value that does not exist. The message lists the possible ones:

```{.python .error}
safety.plot.boxplot("AGE", whiskers="2 iqr")
```
