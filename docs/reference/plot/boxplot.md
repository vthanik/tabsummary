{{signature}}

## See also

| | |
|---|---|
| [`plot.means`](means.md) | The mean of each group at each visit, with its interval |
| [`plot.histogram`](histogram.md) | The whole shape of the values |
| [`over_time`](../over_time.md) | The same numbers as a table |
| [Words of all figures](index.md#words-of-all-figures) | Colors, axes, legend and size |
| [Counts and shapes](../../guide/figures/counts.md) | The guide to it |

## Parameters

`data`
:   Your table, from pandas or Polars. Without `time=` it has one row for each person, with `time=`
    one row for each person and visit.

`value`
:   The column with the numbers, for example `"AVAL"` or `"AGE"`. The box goes from the lower to the
    upper quartile, so half of all values lie in it. The line in the box is the median: half of the
    values are below it. A group with fewer than 5 values is drawn as points, because a box would
    say too much.

`time`
:   The column with the visits, `time="AVISIT"`. Each visit then has one box for each group.

    - A column with texts: the visits have equal distances. The order comes from the data, or from
      `levels={"AVISIT": [...]}`.
    - A column with numbers, such as the week: the distances are true, so week 24 stands far from
      week 2.

    If you leave it out, there is one box for each group.

`whiskers`
:   How far the thin lines go out from the box.

    - `"1.5 iqr"`: to the last value that is not further from the box than 1.5 times its length.
      Values beyond it are called outliers. This is the most common form.
    - `"min, max"`: to the smallest and the largest value. Nothing lies beyond.
    - `"p5, p95"`: from the 5th to the 95th percentile. 90% of the values lie between the ends. Good
      for large groups, where the first form shows many outliers.

`points`
:   Which single values are drawn.

    - `"outliers"`: those beyond the thin lines.
    - `"all"`: every value. Good for small groups.
    - `False`: none. A note counts the values that you do not see.

`mean`
:   `True` adds a diamond at the mean. If it is far from the median, some very large or very small
    values pull it away. `False` leaves it out.

`notches`
:   `True` makes the box narrow around the median. The narrow part shows how exact the median is. If
    the notches of two boxes do not overlap, the two medians probably differ. This is a quick look
    and not a test. In a small group the notch can be longer than the box.

`apart`
:   Visits that are not part of the time line, such as the last value of each person. They stand at
    the right, behind a line. It needs `time=`.

    - One visit: `apart="Last value"`.
    - Several: `apart=["End of treatment", "Follow-up"]`.
    - With a new name: `apart={"End": "End of treatment"}`. Your text stands first, the value in
      your data second.

    At least one visit must stay on the time line.

## Examples

The data are from a public CDISC study: `adsl` has one row for each patient, `adlb` one row for each
laboratory value. ALT is a liver value.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={
        "TRT01A": "Treatment",
        "AGE": "Age (years)",
        "AVAL": "ALT (U/L)",
        "AVISIT": "Visit",
    },
)
```

### One box for each group

Half of the patients are inside the box. The line in it is the median: half of the values are lower,
and half are higher. The diamond is the mean. You can leave out `value=`, as the next examples do.

```python
safety.plot.boxplot(value="AGE")
```

### `time=`: a box at each visit

`where=` chooses one laboratory test. The numbers of patients stand below.

```python
alt = {"PARAMCD": "ALT"}
safety.plot.boxplot(adlb, "AVAL", time="AVISIT", where=alt)
```

### `y_axis=`: a log axis

A few high values press the boxes together. A log axis gives them more room:

```python
safety.plot.boxplot(adlb, "AVAL", time="AVISIT", where=alt, y_axis={"scale": "log"})
```

### `whiskers=`: how far the lines go

`"1.5 iqr"` is what you get if you write nothing. The lines end at the last value that is not
farther from the box than 1.5 times its length. `"min, max"` goes to the lowest and the highest
value:

```python
safety.plot.boxplot(
    adlb,
    "AVAL",
    time="AVISIT",
    where=alt,
    whiskers="min, max",
    y_axis={"scale": "log"},
)
```

`"p5, p95"` leaves out the lowest 5% and the highest 5%:

```python
safety.plot.boxplot(
    adlb,
    "AVAL",
    time="AVISIT",
    where=alt,
    whiskers="p5, p95",
    y_axis={"scale": "log"},
)
```

### `points=`: which values are drawn

`"outliers"` draws the values beyond the lines. You get it if you write nothing. `"all"` draws every
value:

```python
safety.plot.boxplot("AGE", points="all")
```

`False` draws none. A note says how many values are not shown.

```python
safety.plot.boxplot(adlb, "AVAL", time="AVISIT", where=alt, points=False)
```

### `mean=False`: without the diamond

```python
safety.plot.boxplot("AGE", mean=False)
```

### `notches=True`: do the medians differ?

Look at the narrow parts of two boxes. If they do not overlap, the medians probably differ.

```python
liver = pd.read_csv("data/liver.csv")
ts.plot.boxplot(
    liver,
    "albumin",
    by="stage",
    notches=True,
    labels={"albumin": "Albumin (g/dL)", "stage": "Stage of the disease"},
)
```

### `apart=`: a visit that stands at the right

Many trials show the last value of each patient beside the visits. Here we make such rows first.
`apart=` puts them at the right, behind a line.

```python
later = adlb[adlb["AVISITN"] > 1].sort_values("AVISITN")
last = later.drop_duplicates(["USUBJID", "PARAMCD"], keep="last")
both = pd.concat([adlb, last.assign(AVISIT="Last value")])
safety.plot.boxplot(
    both,
    "AVAL",
    time="AVISIT",
    where=alt,
    apart="Last value",
    y_axis={"scale": "log"},
)
```

### `numbers_below=False`: without the numbers of patients

```python
safety.plot.boxplot(
    adlb, "AVAL", time="AVISIT", where=alt, numbers_below=False, y_axis={"scale": "log"}
)
```

### `panels=`: a small figure for each value

```python
safety.plot.boxplot("AGE", panels="SEX", levels={"SEX": {"Women": "F", "Men": "M"}})
```

### When something is wrong

The table has several visits, so a patient has several values. Name the visits with `time=`, or
choose one visit:

```{.python .error}
safety.plot.boxplot(adlb, "AVAL", where=alt)
```

A word that is not known stops, and the message shows the right ones:

```{.python .error}
safety.plot.boxplot("AGE", whiskers="2 iqr")
```
