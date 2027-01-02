{{signature}}

## See also

| | |
|---|---|
| [`plot.bars`](bars.md) | The same percents as bars, easier to compare one by one |
| [`plot.dots`](dots.md) | Percents of two groups, with their difference |
| [`Table.add_count`](../table/add_count.md) | The same percents as a table |
| [Change a figure](../figure.md) | Rings, areas, legend, colors and size: a method for each part |
| [Counts and distributions](../../guide/figures/counts.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with one row for each event, or with one row for each subject. A subject with the same
    event several times is counted once.

`column`
:   Variable to count, for example `column="AEDECOD"`, the name of the event. Each value has a spoke,
    clockwise from the top. At least 3 are needed. `levels` sets the order and the names. Empty
    cells have the spoke [`Missing`](bars.md#missing-values).

`by`
:   Variable with the groups, for example `by="TRT01A"`. Each group has its own line. Default: one line
    for all subjects.

`panels`
:   Variable that splits the figure, for example `panels="SEX"`. Each value has a plot of its own, and
    all plots have the same rings.

`at_least`
:   Shows only events that reach this frequency in at least one group.

    - A percent of the subjects, for example `at_least="10%"`.
    - A number of subjects, for example `at_least=10`.

`sort`
:   Order of the spokes, as in [`plot.bars`](bars.md).

    - `ts.FREQUENCY`: from the most to the least frequent. The default.
    - `ts.EVENTS`: by the number of events.
    - `ts.ALPHABET`: by name.
    - The name of one of your groups, for example `"High Dose"`: by the percent in this group.
    - The name of a numeric variable of your data: the smallest value first.

    If you list the values of the variable in `levels`, that order is used.

    `ts.FREQUENCY` counts subjects, `ts.EVENTS` counts all events.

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
    not counted, and a warning says so. Write the condition as in `where`, with a variable of the
    subjects. All other events do not change.

`percent_of`
:   Denominator of the percentages.

    - `ts.N`: the subjects of the group. The default.
    - `ts.WITH_RECORD`: the subjects of the group with at least one event.
    - A variable of the subjects: the subjects of the group with the same value in it. All subjects of a
      spoke must have the same value, for example `percent_of="STAGE"` if each spoke is a stage. For
      men and women separately, use `panels="SEX"`.

`total`
:   `True` adds a group with all subjects. A text gives it a name, for example `total="All subjects"`.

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

### `column=`: one spoke for each event

The further out the line, the higher the percent of subjects with the event. `column` is the second parameter,
so its name can be left out, as in the next examples:

```python
safety.plot.radar(adae, column="AEDECOD", at_least="10%")
```

### `at_least=`: frequent events only

A percent, as above, or a number of subjects. Here, at least 15 subjects of a group had the event:

```python
safety.plot.radar(adae, "AEDECOD", at_least=15)
```

### `by=`: one line for each group

The groups are already in `safety`. Without `ts.subject_data`, give `id`, `by` and `out_of` in the call:

```python
ts.plot.radar(
    adae,
    "AEDECOD",
    id="USUBJID",
    by="TRT01A",
    out_of=adsl,
    at_least="10%",
)
```

### `levels=`: select and order the lines

Two of the three groups, with the high dose first:

```python
safety.plot.radar(
    adae,
    "AEDECOD",
    at_least="10%",
    levels={"TRT01A": ["High Dose", "Placebo"]},
)
```

A group can contain others. Here, the two doses together are one more line:

```python
safety.plot.radar(
    adae,
    "AEDECOD",
    at_least="15%",
    levels={
        "TRT01A": {
            "Placebo": "Placebo",
            "Low Dose": "Low Dose",
            "High Dose": "High Dose",
            "Any dose": ["Low Dose", "High Dose"],
        }
    },
)
```

### `total=`: a line for all subjects

```python
safety.plot.radar(adae, "AEDECOD", at_least="15%", total="All subjects")
```

### Lines without areas

Each line has a light area within it. `.bands(visible=False)` leaves only the lines:

```python
plot = safety.plot.radar(adae, "AEDECOD", at_least="10%")
plot.bands(visible=False)
```

### `sort=`: the order of the spokes

By the percent in one group:

```python
safety.plot.radar(adae, "AEDECOD", at_least="10%", sort="High Dose")
```

### `ascending=`: turn the order around

`ascending=True` puts the smallest first:

```python
safety.plot.radar(adae, "AEDECOD", at_least="10%", ascending=True)
```

### The rings

The rings are the y axis. `limits` ends with the percent at the outer ring, and `ticks` sets the rings:

```python
plot.y_axis(limits=(0, 40), ticks=[20, 40])
```

The center is always 0. The outer ring cannot be lower than the highest percent, because a line cannot
leave the plot.

### `where=`: selected events

Only the events that began under treatment:

```python
safety.plot.radar(
    adae, "AEDECOD", where={"TRTEMFL": "Y"}, at_least="10%"
)
```

### `panels=`: one plot for each value

The 100% is the group in the panel, for example all women on the high dose. With `at_least`, an
event that is frequent in one panel has a spoke in all of them:

```python
safety.plot.radar(adae, "AEDECOD", at_least="15%", panels="SEX")
```

### `percent_of=`: another denominator

The percent of the subjects who had any adverse event:

```python
safety.plot.radar(adae, "AEDECOD", at_least="10%", percent_of=ts.WITH_RECORD)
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
)
```

### `labels=`: label the variables

The notes below the figure contain the label instead of the name of the variable:

```python
safety.plot.radar(
    adae,
    "AEDECOD",
    at_least="15%",
    panels="SEX",
    labels={"AEDECOD": "Adverse event"},
)
```

### Errors

A radar plot needs at least 3 spokes:

```{.python .error}
safety.plot.radar(adae, "AEDECOD", at_least="30%")
```
