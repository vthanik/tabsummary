{{signature}}

## See also

| | |
|---|---|
| [`plot.dots`](dots.md) | Percents of the groups, with the difference between them |
| [`plot.butterfly`](butterfly.md) | Bars of two groups back to back |
| [`counts`](../counts.md) | Number of subjects with an event |
| [Size of an effect](../../guide/figures/effects.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each event. A subject with several rows is counted once. Subjects
    without an event are not in it, so the figure also needs all subjects, from `ts.subject_data` or
    `out_of`.

`column`
:   Column with the name of the event, for example `"AEDECOD"`. Each value becomes a point.

`compare`
:   Reference group, for example `compare="Placebo"`. Required. Points at the right are events that were
    more frequent than in this group. If there are several other groups, each has its own color and
    symbol.

`measure`
:   How two groups are compared.

    - `"difference"`: difference of the percentages. 30% against 10% is 20 percentage points.
    - `"risk ratio"`: ratio of the percentages. 30% against 10% is 3.
    - `"odds ratio"`: ratio of the odds. 30% against 10% is 3.9. For rare events it is close to the
      risk ratio.

    Ratios are drawn on a log axis. If nobody in a group had the event, an arrow at the edge marks
    the point.

`test`
:   Test for the p-values, which are not adjusted for multiple testing.

    - `"fisher"`: Fisher's exact test, also valid for rare events.
    - `"chi-square"`: the chi-square test. A note counts the events with an expected count below 5.

`p_line`
:   P-value at which a dashed line is drawn: `p_line=0.01`. Points above it are filled, points below
    it are open. `None` removes the line and fills all points.

`named`
:   Points to label with the name of the event.

    - A number, for example `named=5`: the 5 points with the smallest p-values above the line of
      `p_line`. The default is 10. The number applies to all compared groups together, and with
      `panels` to each panel. `named=0` draws no labels.
    - The name of an event, or a list of names, for example `named=["Dizziness", "Nausea"]`: these
      events, also below the line.

    Labels that do not fit are not shown, and a note counts them.

`at_least`
:   Shows only events that reach this frequency in at least one group: a percent, for example
    `at_least="5%"`, or a number of subjects, for example `at_least=10`. Default: all events. A note
    states the limit.

`at_risk`
:   For events that only some subjects can have. Give the name of the event first, then the condition
    for the subjects who can have it, for example `at_risk={"Prostate cancer": {"SEX": "M"}}`. The
    percent of this event is then calculated only for the men. If another subject has the event, it is
    not counted, and a warning says so. Write the condition as in `where`, with a column of the
    subjects. All other events do not change.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, and `adae` one row
for each adverse event. `TRTEMFL` is `Y` for events that began on treatment. `admh` contains the diseases that
the subjects had before the study.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
admh = pd.read_csv("data/admh.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "High Dose"]},
    labels={"AEDECOD": "Adverse event"},
)
```

### `compare=`: compare each event

Each point is an adverse event. Events on the right are more frequent with the high dose, and a
higher point has a smaller p-value. The dashed line is at p = 0.05. With this many tests, some
p-values are small by chance, so the figure indicates which events to examine and proves
nothing:

```python
began = {"TRTEMFL": "Y"}
safety.plot.volcano(adae, "AEDECOD", where=began, compare="Placebo")
```

### `column=`: another column

`AEBODSYS` is the system organ class of each event. A subject is counted once in each class:

```python
safety.plot.volcano(adae, column="AEBODSYS", where=began, compare="Placebo")
```

Other events work in the same way, here the medical history. The diseases began before the treatment, so any
difference is due to chance:

```python
safety.plot.volcano(
    admh, "MHDECOD", compare="Placebo", named=5, labels={"MHDECOD": "Disease"}
)
```

### Three groups

Each group is compared with placebo and has its own color and symbol:

```python
safety.plot.volcano(
    adae,
    "AEDECOD",
    where=began,
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    compare="Placebo",
    named=3,
)
```

The figure has 3 names in total, not 3 for each dose. The notes explain why you see fewer points
than events:

| Note | Meaning |
|---|---|
| `368 points at 58 positions` | Events with the same numbers of subjects lie on each other |
| `92 comparisons with no events` | Nobody in the two groups had the event, so there is no point |
| `8 more events above the line not labeled` | They have no name, because of `named` |

### `named=`: label events

An integer labels the events with the smallest p-values above the line. The default is 10:

```python
safety.plot.volcano(adae, "AEDECOD", where=began, compare="Placebo", named=4)
```

A list labels these events wherever they are:

```python
safety.plot.volcano(
    adae,
    "AEDECOD",
    where=began,
    compare="Placebo",
    named=["Dizziness", "Nausea", "Diarrhoea"],
)
```

### `p_line=`: the significance line

Points above the line are filled, the others are open:

```python
safety.plot.volcano(adae, "AEDECOD", where=began, compare="Placebo", p_line=0.01)
```

`None` removes the line:

```python
safety.plot.volcano(
    adae, "AEDECOD", where=began, compare="Placebo", p_line=None, named=3
)
```

### `measure=`: choose the measure

The default is `"difference"`, one percent minus the other. The risk ratio is one percent
divided by the other:

```python
safety.plot.volcano(
    adae, "AEDECOD", where=began, compare="Placebo", measure="risk ratio", named=5
)
```

The odds ratio is the ratio of the odds, the number of subjects with the event divided by the
number without it:

```python
safety.plot.volcano(
    adae, "AEDECOD", where=began, compare="Placebo", measure="odds ratio", named=5
)
```

### `test=`: choose the test

The default is Fisher's exact test, which is also valid for rare events. The alternative is the
chi-square test:

```python
safety.plot.volcano(
    adae, "AEDECOD", where=began, compare="Placebo", test="chi-square", named=5
)
```

### `at_least=`: frequent events only

As a percent:

```python
safety.plot.volcano(
    adae, "AEDECOD", where=began, compare="Placebo", at_least="5%", named=5
)
```

As a number of subjects in at least one group:

```python
safety.plot.volcano(
    adae, "AEDECOD", where=began, compare="Placebo", at_least=3, named=5
)
```

### `at_risk=`: events that only some subjects can have

Only men have a prostate, so the percent of these events is calculated for the men:

```python
safety.plot.volcano(
    adae,
    "AEDECOD",
    where=began,
    compare="Placebo",
    at_risk={
        "Benign prostatic hyperplasia": {"SEX": "M"},
        "Prostate cancer": {"SEX": "M"},
    },
    named=["Benign prostatic hyperplasia", "Prostate cancer"],
)
```

### `panels=`: one panel for each sex

```python
safety.plot.volcano(
    adae,
    "AEDECOD",
    where=began,
    compare="Placebo",
    panels="SEX",
    levels={"SEX": {"Women": "F", "Men": "M"}},
    named=3,
)
```

### Errors

The figure requires `compare`:

```{.python .error}
safety.plot.volcano(adae, "AEDECOD")
```

An event that does not exist:

```{.python .error}
safety.plot.volcano(adae, "AEDECOD", compare="Placebo", named=["Diziness"])
```
