{{signature}}

## See also

| | |
|---|---|
| [`plot.shift`](shift.md) | Laboratory values after baseline against baseline |
| [`plot.profile`](profile.md) | Values, doses and events of one subject |
| [`counts`](../counts.md) | Number of subjects with an event |
| [Laboratory values](../../guide/figures/laboratory.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject, test and visit. It may contain other tests. Exclude
    visits before treatment with `where`, for example `where={"AVISITN": ">1"}` if visit number 1 is the
    baseline.

`value`
:   Numeric column with the measured values: `value="AVAL"`. The highest value of each subject is
    used.

`test`
:   Column with the name of the test: `test="PARAMCD"`. `liver` and `bilirubin` refer to its values.

`liver`
:   Liver enzyme, as named in the column of `test`.

    - A single test, for example `liver="ALT"`.
    - A list of tests, for example `liver=["ALT", "AST"]`. The highest value of all of them is used,
      as in the usual definition.
    - Alkaline phosphatase, for an injury of the bile ducts, for example `liver="ALP"`. Hy's law does not
      apply to it, so the upper right quadrant is then called `Both high`.

`bilirubin`
:   Name of total bilirubin in the column of `test`, for example `bilirubin="BILI"`. Do not use direct
    bilirubin.

`upper`
:   Upper limit of normal, by which all values are divided.

    - `upper=1`: if the values are multiples of the limit already.
    - A column with the limit of each row, for example `upper="ANRHI"`.

`time`
:   Numeric column with the day: `time="ADY"`. The two elevations must then occur within
    `within_days`. A subject with both, but further apart, is marked with a cross and counted in
    parentheses, such as `(+1)`. Default: at any time.

`within_days`
:   Maximum number of days between the two elevations. Requires `time`. Default: 30. A note
    gives the number.

`limits`
:   Thresholds as multiples of the upper limit of normal, for the liver enzyme (greater than or
    equal) and for bilirubin (greater than). The default, `(3, 2)`, is the usual definition of Hy's
    law.

`numbers`
:   Text beside the name of each quadrant.

    - `"n"`: number of subjects, the default.
    - `"n (%)"`: also the percent of all subjects in the plot, or in the panel.

`legend_numbers`
:   Results in the legend, beside the name of each group.

    - `True`: all available results.
    - `False`: names only.
    - `"n"`: the number of subjects.
    - `"possible"`: the number in the upper right quadrant.
    - A list of these names, for example `["n", "possible"]`.
    - A Python format, for example `"{possible}/{n}"`.
    - A dictionary with your own headings. Each value is a name or a format.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, and `adlb` one row
for each subject, laboratory test and visit. ALT and AST are liver enzymes, and `ANRHI` is the
upper limit of normal.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"TRT01A": "Treatment"},
)
after = {"AVISITN": ">1"}
```

### `test=`, `bilirubin=`: identify the tests

`test` is the column with the name of the test. `liver` and `bilirubin` are its values for the
liver enzyme and total bilirubin, and `upper` is the column with the upper limit of normal.
`where` excludes the visit before treatment.

```python
safety.plot.hys_law(
    adlb,
    value="AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
)
```

### Without `ts.subject_data`

This small simulated data frame has four subjects. Subjects 1 and 2 are in the upper right
quadrant and require a closer review:

```python
labs = pd.DataFrame({
    "patient": [1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4],
    "test": ["ALT", "AST", "BILI"] * 4,
    "day": [29, 29, 36, 29, 29, 120, 15, 15, 15, 57, 57, 57],
    "value": [210, 150, 52, 190, 100, 48, 40, 150, 14, 25, 22, 11],
    "limit": [40, 35, 21] * 4,
})
ts.plot.hys_law(
    labs,
    "value",
    id="patient",
    test="test",
    liver="ALT",
    bilirubin="BILI",
    upper="limit",
)
```

### `liver=`: ALT, AST or both

With a list, the higher value of the two is used. Subject 3 has a normal ALT but a high AST, and
moves to the right:

```python
ts.plot.hys_law(
    labs,
    "value",
    id="patient",
    test="test",
    liver=["ALT", "AST"],
    bilirubin="BILI",
    upper="limit",
)
```

### `time=`: elevations close in time

Set the column with the day. Both values must then be high within 30 days. Subject 2 had the
high bilirubin three months after the high ALT and is drawn as a cross:

```python
ts.plot.hys_law(
    labs,
    "value",
    id="patient",
    test="test",
    liver="ALT",
    bilirubin="BILI",
    upper="limit",
    time="day",
)
```

### `within_days=`: the time window

With 100 days, both subjects are possible cases:

```python
ts.plot.hys_law(
    labs,
    "value",
    id="patient",
    test="test",
    liver="ALT",
    bilirubin="BILI",
    upper="limit",
    time="day",
    within_days=100,
)
```

How subjects are classified:

| Subject | Result |
|---|---|
| Liver enzyme is exactly 3 times the limit | Elevated |
| Bilirubin is exactly 2 times the limit | Not elevated, it must be above |
| Both are elevated within the time window | Possible case |
| Both are elevated, but further apart | Cross, counted as `(+1)`. Not a possible case |
| Both are elevated, but a day is missing | Not a possible case, with a note |
| One of the two tests is missing | Not shown, with a note |

### `upper=`: the upper limit of normal

If your column contains multiples of the upper limit, use `upper=1`:

```python
labs["times"] = labs["value"] / labs["limit"]
ts.plot.hys_law(
    labs,
    "times",
    id="patient",
    test="test",
    liver="ALT",
    bilirubin="BILI",
    upper=1,
)
```

### `limits=`: change the thresholds

The first number applies to the liver test, the second to bilirubin. The defaults are 3 and 2.
Lower limits detect more subjects:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    time="ADY",
    where=after,
    limits=(1.5, 1),
)
```

### `numbers=`: percent in the quadrants

The percent is calculated from all subjects with both tests in the plot:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
    numbers="n (%)",
)
```

### `panels=`: one panel for each value of a column

The numbers in the quadrants then have no text, and a note explains them:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
    panels="SEX",
    levels={"SEX": {"Women": "F", "Men": "M"}},
)
```

### `marks=`: highlight subjects

A symbol marks the subjects that fulfill the condition. Here, these are the subjects with a high
ALT before the first dose:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
    marks={
        "ALT high at baseline": {
            "data": adlb,
            "where": {"PARAMCD": "ALT", "ANRIND": "HIGH", "AVISITN": 1},
            "symbol": "square",
            "color": "black",
            "fill": False,
        }
    },
)
```

`"possible": True` marks the subjects in the upper right quadrant with a circle around the point.
No subject of this study is above the usual limits, so this example has lower ones:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
    limits=(1, 1),
    marks={"Both values high": {"possible": True, "color": "red"}},
)
```

### `texts=`: names of the quadrants

The name of a quadrant changes in the figure, the legend and the note. An empty text removes the name
and its number:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
    texts={"Possible Hy's law": "Potential case", "Neither high": ""},
)
```

### `x_axis=`, `y_axis=`, `colors=`

Both axes are logarithmic by default. `"linear"` changes this:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
    x_axis={"scale": "linear", "ticks": "every 1", "min": 0, "max": 5},
    y_axis={"scale": "linear", "ticks": "every 1", "min": 0, "max": 3},
    colors={"Placebo": "#7a7a7a", "Low Dose": "#e08a00", "High Dose": "#a3123a"},
)
```

[Shared parameters of all figures](index.md#shared-parameters)

### List the possible cases

`.numbers` has one row for each subject. `possible` is true for the possible cases:

```python
figure = ts.plot.hys_law(
    labs,
    "value",
    id="patient",
    test="test",
    liver=["ALT", "AST"],
    bilirubin="BILI",
    upper="limit",
    time="day",
)
figure.numbers[["subject", "liver", "bilirubin", "possible"]]
```

### `legend_numbers=`: statistics in the legend

`"n"` is the number of subjects, and `"possible"` the number in the upper right quadrant:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
    legend_numbers=["n", "possible"],
)
```

### Errors

The names of the tests are required:

```{.python .error}
safety.plot.hys_law(adlb, "AVAL", where=after)
```

A value that is not in the column:

```{.python .error}
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="TBL",
    upper="ANRHI",
    where=after,
)
```

The liver test and bilirubin must be different tests:

```{.python .error}
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver=["ALT", "BILI"],
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
)
```
