{{signature}}

## See also

| | |
|---|---|
| [`plot.hys_law`](hys_law.md) | ALT or AST against bilirubin, to detect liver injury |
| [`plot.scatter`](scatter.md) | Two numeric columns against each other |
| [`crosstab`](../crosstab.md) | Table of two categories, such as a laboratory shift |
| [Laboratory values](../../guide/figures/laboratory.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject, test and visit. Select a test with `where`, for example
    `where={"PARAMCD": "ALT"}`, or use `panels` for one panel each.

`value`
:   Numeric column with the measured values, for example `value="AVAL"`. Its label is used for both axes,
    so include the unit in `labels`, for example `labels={"AVAL": "ALT (U/L)"}`.

`start`
:   Baseline value of each subject. Required.

    - A column with the baseline value, for example `start="BASE"`. Every row then counts as a later
      value, so exclude the baseline visit with `where`.
    - A condition that selects the baseline rows, for example `start={"AVISIT": "Baseline"}` or
      `{"ABLFL": "Y"}`. All other rows are later values.

    The two can give different values, so check which one your analysis plan defines. Two different
    baseline values of a subject raise an error. Subjects without a baseline or a later value are
    not shown, and a note counts them.

`take`
:   Later value to show.

    - `"highest"`: for tests where high values are critical, such as ALT.
    - `"lowest"`: for tests where low values are critical, such as hemoglobin.
    - `"last"`: the last value. Requires `time`.

`time`
:   Numeric column with the day or the number of the visit, for example `time="ADY"`. Required for
    `take="last"`. For the other choices it is optional: if `start` is a condition, only values
    after baseline are then used.

`low`
:   Lower limit of normal, drawn as a dashed line. The legend then shows how many of the subjects
    who were not low at baseline became low.

    - A number, the same for all subjects, for example `low=2.1`.
    - A column, for example `low="ANRLO"`. Each subject is compared with their own limit.
    - A dictionary with one of these and a text to write at the line, for example `low={"ANRLO":
      "LLN"}`.

`high`
:   Upper limit of normal, written as in `low`, for example `high=21` or `high="ANRHI"`. The legend then
    shows how many became high. If the limit differs between subjects, a band covers the range of the
    limits.

    High is counted on the highest value after baseline and low on the lowest, whichever value
    `take` draws, so no change is overlooked. With `take="last"`, only the last value counts.

`diagonal`
:   Lines at the same change for all subjects.

    - `True`: one line at no change.
    - `False`: no line.
    - A list of changes, for example `[0, 20]`: a line at no change, and a dotted one at an increase by
      20. A negative number is a decrease. Without the 0, there is no line at no change.
    - A dictionary with a text to write at each line, for example `{0: "", 20: "+20"}`.

`multiples`
:   If `True`, divides the values of each subject by their upper limit of normal, so that 2 means
    twice the limit. Requires `high`. Use it if the limits differ a lot, or for tests with different
    units in `panels`.

`legend_numbers`
:   Results in the legend, beside the name of each group.

    - `True`: all available results.
    - `False`: names only.
    - `"n"`: the number of subjects.
    - `"high"` or `"low"`: the number who became high or low. They require the parameters `high` and
      `low`.
    - A list of these, for example `["n", "high"]`.
    - A Python format, for example `"{high} of {high_of}"`.
    - A dictionary with your own headings. Each value is the name of a result or a format.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, and `adlb` one row
for each subject, laboratory test and visit. ALT is a liver enzyme, and `Baseline` is the visit
before the first dose. `ANRHI` is the upper limit of normal.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
alt = {"PARAMCD": "ALT"}
```

### One point for each subject

The horizontal axis is the ALT at baseline, and the vertical axis the highest ALT after
baseline. Points above the diagonal line are increases.

```python
ts.plot.shift(
    adlb,
    value="AVAL",
    id="USUBJID",
    where=alt,
    start={"AVISIT": "Baseline"},
    labels={"AVAL": "ALT (U/L)"},
)
```

### Compare the groups of a study

`ts.subject_data` contains the subjects and their treatment, so `id` and `by` are not needed:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"TRT01A": "Treatment", "AVAL": "ALT (U/L)"},
)
safety.plot.shift(adlb, "AVAL", where=alt, start={"AVISIT": "Baseline"})
```

### `start=`: the baseline value

In the first example, `{"AVISIT": "Baseline"}` selects the rows with the baseline value. If the
baseline value is in a column of each row, pass the name of the column. In this case, exclude
the rows of the baseline visit, because every row counts as a later value:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": "ALT", "AVISITN": ">1"},
    start="BASE",
)
```

### `high=`: the upper limit of normal

One number applies to all subjects. The legend counts the subjects who became high:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": "BILI"},
    start={"AVISIT": "Baseline"},
    high=21,
    labels={"AVAL": "Bilirubin (umol/L)"},
)
```

A column, if the limit differs between subjects. Each value is compared with the limit of the
subject, and the band shows the range of the limits. The log axis spreads out the low values:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    high="ANRHI",
    y_axis="log",
)
```

### `low=`: the lower limit of normal

For calcium, low values matter. `take="lowest"` uses the lowest value after baseline:

```python
calcium = {"AVAL": "Calcium (mmol/L)"}
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": "CA"},
    start={"AVISIT": "Baseline"},
    take="lowest",
    low=2.1,
    labels=calcium,
)
```

`low` and `high` together:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": "CA"},
    start={"AVISIT": "Baseline"},
    take="lowest",
    low=2.1,
    high="ANRHI",
    labels=calcium,
)
```

### `diagonal=`: lines for a change

The numbers have the unit of the test, or with `multiples=True` count multiples of the upper limit.
A dotted line shows an increase of ALT by 20 U/L:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    diagonal=[0, 20],
)
```

The next dotted line shows a decrease by 0.2 mmol/L. The dictionaries in `low` and `high` name the
limits at their lines:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": "CA"},
    start={"AVISIT": "Baseline"},
    take="lowest",
    low={2.1: "LLN"},
    high={"ANRHI": "ULN"},
    diagonal={0: "", -0.2: "-0.2"},
    labels=calcium,
)
```

### `take=`, `time=`: choose the value after baseline

The default is `"highest"`. `"last"` uses the last visit of each subject and requires `time`,
the column with the day or the number of the visit:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    take="last",
    time="ADY",
    high="ANRHI",
)
```

### `multiples=`: multiples of the upper limit

Both values are divided by the upper limit of the subject, so the limit is `1` for all subjects:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    high="ANRHI",
    multiples=True,
)
```

### `panels=`: one panel for each test

The title of each panel gives the number of subjects who became high, and with `low` also those
who became low. With `multiples=True`, tests with different units share the same axes:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": ["ALT", "BILI"]},
    start={"AVISIT": "Baseline"},
    high="ANRHI",
    multiples=True,
    panels="PARAMCD",
    levels={"PARAMCD": {"ALT": "ALT", "Bilirubin": "BILI"}},
    labels={"AVAL": "Value"},
)
```

A panel for each visit:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": "ALT", "AVISITN": ">1"},
    start="BASE",
    high="ANRHI",
    panels="AVISIT",
)
```

### `marks=`: highlight subjects

A symbol marks the subjects that fulfill the condition, here those with a high bilirubin.
`"data"` is the data frame that contains it:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    high="ANRHI",
    marks={
        "Bilirubin high after baseline": {
            "data": adlb,
            "where": {"PARAMCD": "BILI", "ANRIND": "HIGH", "AVISITN": ">1"},
            "symbol": "square",
            "color": "black",
            "fill": False,
        }
    },
)
```

### `x_axis=`, `y_axis=`, `colors=`, `symbols=`

Both axes have the same range, so a setting of one axis applies to both. A value beyond the
range is drawn as a triangle at the edge:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    x_axis={"label": "ALT before the first dose (U/L)", "min": 0, "max": 100},
    y_axis={"label": "Highest ALT under treatment (U/L)", "ticks": "every 20"},
    colors={"Placebo": "#7a7a7a", "Low Dose": "#e08a00", "High Dose": "#a3123a"},
    symbols={"Placebo": "circle", "Low Dose": "triangle", "High Dose": "diamond"},
)
```

[Shared parameters of all figures](index.md#shared-parameters)

### Get the numbers

`.numbers` has one row for each point:

```python
figure = safety.plot.shift(
    adlb, "AVAL", where=alt, start={"AVISIT": "Baseline"}, high="ANRHI"
)
figure.numbers.head(4)
```

### `legend_numbers=`: statistics in the legend

`"n"` is the number of subjects, `"high"` the number who changed from normal to high, and
`"low"` from normal to low:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    high="ANRHI",
    legend_numbers={"n": "n", "Normal to high": "{high} of {high_of}"},
)
```

### Errors

`take="last"` requires `time`:

```{.python .error}
safety.plot.shift(adlb, "AVAL", where=alt, start={"AVISIT": "Baseline"}, take="last")
```

With two tests, a subject has two baseline values:

```{.python .error}
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": ["ALT", "BILI"]},
    start={"AVISIT": "Baseline"},
)
```
