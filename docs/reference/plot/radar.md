{{signature}}

## See also

| | |
|---|---|
| [`plot.bars`](bars.md) | The same percents as bars, easier to compare one by one |
| [`plot.dots`](dots.md) | Percents of two groups, with their difference |
| [`counts`](../counts.md) | The same percents as a table |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Counts and distributions](../../guide/figures/counts.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each event, or with one row for each subject. A subject with the same
    event several times is counted once.

`column`
:   Column to count, for example `column="AEDECOD"`, the name of the event. Each value has a spoke,
    clockwise from the top. At least 3 are needed. `levels` sets the order and the names. Empty
    cells have the spoke [`Missing`](bars.md#missing-values).

`at_least`
:   Shows only events that reach this frequency in at least one group.

    - A percent of the subjects, for example `at_least="10%"`.
    - A number of subjects, for example `at_least=10`.

`sort`
:   Order of the spokes, as in [`plot.bars`](bars.md).

    - `"subjects"`: from the most to the least frequent. The default.
    - `"events"`: by the number of events.
    - `"alphabet"`: by name.
    - The name of one of your groups, for example `"High Dose"`: by the percent in this group.
    - The name of a numeric column of your data: the smallest value first.

    If you list the values of the column in `levels`, that order is used.

`ascending`
:   Direction of `sort`, as in pandas. By default, each value of `sort` has the direction described
    above.

    - `True`: smallest number first, or A to Z.
    - `False`: largest number first, or Z to A.
    - A list with one value for each rule, if `sort` is a list: `sort=["Placebo", "High Dose"],
      ascending=[False, True]`.


`at_risk`
:   For events that only some subjects can have. Give the name of the event first, then the condition
    for the subjects who can have it, for example `at_risk={"Prostate cancer": {"SEX": "M"}}`. The
    percent of this event is then calculated only for the men. If another subject has the event, it is
    not counted, and a warning says so. Write the condition as in `where`, with a column of the
    subjects. All other events do not change.

`percent_of`
:   Denominator of the percentages.

    - `"group"`: the subjects of the group. The default.
    - `"any event"`: the subjects of the group with at least one event.
    - A column of the subjects: the subjects of the group with the same value in it. All subjects of a
      spoke must have the same value, for example `percent_of="STAGE"` if each spoke is a stage. For
      men and women separately, use `panels="SEX"`.

`fill`
:   If `True`, the area inside the line has a light color. `fill=False` draws the lines only.

## Examples

The data come from a public CDISC study of a patch against Alzheimer's disease. `adae` has one row for
each adverse event.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
```

### `column=` and `at_least=`: one spoke for each event

The further out the line, the higher the percent of subjects with the event:

```python
safety.plot.radar(adae, column="AEDECOD", at_least="10%")
```

### `fill=`: lines only

`levels` selects two of the three groups:

```python
safety.plot.radar(
    adae,
    "AEDECOD",
    at_least="10%",
    levels={"TRT01A": ["Placebo", "High Dose"]},
    fill=False,
)
```

### `sort=`: order of the spokes

By the percent in one group:

```python
safety.plot.radar(adae, "AEDECOD", at_least="10%", sort="High Dose")
```

`ascending=True` starts with the smallest percent:

```python
safety.plot.radar(
    adae, "AEDECOD", at_least="10%", sort="High Dose", ascending=True
)
```

### `y_axis=`: the rings

`"max"` is the percent at the outer ring, and `"ticks"` sets the rings:

```python
safety.plot.radar(
    adae, "AEDECOD", at_least="10%", y_axis={"max": 40, "ticks": "every 20"}
)
```

`"max"` cannot be lower than the highest percent, because a line cannot leave the plot. The rings
always start at 0, and only `"max"`, `"ticks"` and `"show"` apply.

### `panels=`: one radar for each value

The 100% is the group in the panel, for example all women on the high dose. With `at_least`, an
event that is frequent in one panel has a spoke in all of them:

```python
safety.plot.radar(adae, "AEDECOD", at_least="15%", panels="SEX")
```

### `percent_of=`: another denominator

The percent of the subjects who had any adverse event:

```python
safety.plot.radar(adae, "AEDECOD", at_least="10%", percent_of="any event")
```

### `at_risk=`: events that only some subjects can have

Only men have a prostate, and only women have a vagina. The percent of these two events is calculated
for the men and for the women:

```python
safety.plot.radar(
    adae,
    "AEDECOD",
    levels={
        "AEDECOD": [
            "Benign prostatic hyperplasia", "Vaginal mycosis", "Headache", "Vomiting"
        ]
    },
    at_risk={
        "Benign prostatic hyperplasia": {"SEX": "M"},
        "Vaginal mycosis": {"SEX": "F"},
    },
    labels={"AEDECOD": "Adverse event"},
)
```

### Errors

A radar plot needs at least 3 spokes:

```{.python .error}
safety.plot.radar(adae, "AEDECOD", at_least="30%")
```
