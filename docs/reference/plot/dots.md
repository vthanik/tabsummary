{{signature}}

## See also

| | |
|---|---|
| [`counts`](../counts.md) | Number of subjects with an event |
| [`plot.volcano`](volcano.md) | Effect and p-value of every event |
| [`plot.butterfly`](butterfly.md) | Bars of two groups back to back |
| [`plot.forest`](forest.md) | Forest plot: estimates with their intervals |
| [Size of an effect](../../guide/figures/effects.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each event. A subject with several rows is counted once. Subjects
    without an event are not in it, so the figure also needs all subjects, from `ts.subject_data` or
    `out_of`.

`column`
:   Column with the name of the event, for example `"AEDECOD"`. Each value becomes a row of the figure.
    Empty cells have the row [`Missing`](bars.md#missing-values).

`compare`
:   Name of the reference group, for example `compare="Placebo"`. The figure then has a second part at
    the right with the comparison of each other group and its interval. `measure`, `numbers_beside`,
    `effect_axis`, `method` and `confidence` apply only to this part.

`measure`
:   How two groups are compared.

    - `"difference"`: difference of the percentages. 30% against 10% is 20 percentage points.
    - `"risk ratio"`: ratio of the percentages. 30% against 10% is 3.
    - `"odds ratio"`: ratio of the odds. 30% against 10% is 3.9. For rare events it is close to the
      risk ratio.

    Ratios are drawn on a log axis. If nobody in a group had the event, there is no ratio.

`heading`
:   Column with the class of the event: `heading="AEBODSYS"`. Each class is shown as a bold heading
    with its events below it, and `sort` applies within each class. Default: one list.

`at_least`
:   Shows only events that reach this frequency in at least one group: a percent, `at_least="5%"`,
    or a number of subjects, `at_least=10`. Default: all events. A note states the limit.

`sort`
:   Order of the events, from top to bottom.

    - `"effect"`: the largest difference or ratio first. Default with `compare`.
    - `"subjects"`: most subjects first. Default without `compare`.
    - `"events"`: most rows first. A subject can count several times.
    - `"alphabet"`: alphabetical.
    - The name of one of your groups, for example `"High Dose"`: the highest percent in this group
      first.
    - The name of a numeric column of your data: the smallest value first.
    - A list of these, for example `["High Dose", "alphabet"]`: the second rule breaks ties of the first.
      `"effect"` cannot be part of a list.
    - With `heading`, a dictionary with a rule for the classes and one for the events within them, for
      example `{"AEBODSYS": "alphabet", "AEDECOD": "subjects"}`.

    For your own selection and order, list the events in `levels` instead: `{"AEDECOD": ["Nausea",
    "Vomiting"]}`.

`ascending`
:   Direction of `sort`, as in pandas. By default, each value of `sort` has the direction described
    above.

    - `True`: smallest number first, or A to Z.
    - `False`: largest number first, or Z to A.
    - A list with one value for each rule, if `sort` is a list: `sort=["Placebo", "High Dose"],
      ascending=[False, True]`.
    - A dictionary with the same columns, if `sort` is a dictionary, for example
      `{"AEBODSYS": False}`.


`at_risk`
:   For events that only some subjects can have. Give the name of the event first, then the condition
    for the subjects who can have it, for example `at_risk={"Prostate cancer": {"SEX": "M"}}`. The
    percent of this event is then calculated only for the men. If another subject has the event, it is
    not counted, and a warning says so. Write the condition as in `where`, with a column of the
    subjects. All other events do not change.

`percents`
:   Also prints the percentages. Default: `False`.

    - `"beside"`: each percent beside its dot, in the color of the group.
    - `"columns"`: columns with n (%) between the names and the dots, one for each group.

`numbers_beside`
:   If `True`, prints the effects and their intervals at the right. `False` makes the figure
    narrower.

`effect_axis`
:   Settings of the axis of the comparisons, with the same keys as
    [`x_axis`](index.md#x_axis-and-y_axis-label-and-limits): `{"ticks": "every 20", "min": -20, "max": 40,
    "label": "High dose minus placebo"}`. `x_axis` is the axis of the percentages.

`effect_line`
:   Look of the line of no effect, at 0 or, for a ratio, at 1: `{"color": "red", "line_type":
    "dashed"}`. The line types are those of [`line_types`](index.md#line_types-all-five-line-types). Default: a thin black
    line.

`method`
:   Method for the confidence interval of the comparison. The first one of each line is the default.

    - `"difference"`: `"newcombe"`, `"newcombe corrected"`, `"miettinen-nurminen"`, `"mee"`,
      `"wald"`, `"wald corrected"`, `"agresti-caffo"`, `"hauck-anderson"`, `"exact"`, `"exact
      plain"`.
    - `"risk ratio"`: `"log"`, `"miettinen-nurminen"`, `"koopman"`.
    - `"odds ratio"`: `"log"`, `"exact"`, `"mid-p"`, `"miettinen-nurminen"`.

    [About these methods](../compare.md#method-the-method-of-the-interval).

`confidence`
:   Confidence level, between 0 and 1: `confidence=0.90` gives 90% intervals. Requires `compare`.

`per_page`
:   Maximum number of events on a page: `per_page=15`. The others continue on the next page with the
    same axes. Default: 20, or fewer with three or more groups. The events are distributed evenly
    over the pages.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, and `adae` one row
for each adverse event. `TRTEMFL` is `Y` for events that began on treatment. `adcm` contains the medications,
`admh` the medical history, and `addv` the protocol deviations, which are simulated.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adcm = pd.read_csv("data/adcm.csv")
admh = pd.read_csv("data/admh.csv")
addv = pd.read_csv("data/addv.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AEDECOD": "Adverse event"},
)
```

### The percent in each group

`at_least` selects the more frequent events. A subject with several events of the same name is
counted once:

```python
safety.plot.dots(adae, "AEDECOD", where={"TRTEMFL": "Y"}, at_least="12%")
```

### `column=`: another column

`AEBODSYS` is the system organ class of each event. A subject is counted once in each class:

```python
safety.plot.dots(
    adae,
    column="AEBODSYS",
    where={"TRTEMFL": "Y"},
    at_least="20%",
    labels={"AEBODSYS": "System organ class"},
)
```

Other events work in the same way, here the medication classes and the diseases before the study:

```python
safety.plot.dots(adcm, "CMCLAS", labels={"CMCLAS": "Medication class"})
```

```python
safety.plot.dots(admh, "MHDECOD", at_least="15%", labels={"MHDECOD": "Disease"})
```

### `compare=`: the difference from a reference group

The right panel shows the percent of each group minus the percent with placebo, with the 95%
confidence interval. The largest difference is at the top:

```python
frequent = {"where": {"TRTEMFL": "Y"}, "at_least": "12%"}
safety.plot.dots(adae, "AEDECOD", compare="Placebo", **frequent)
```

A figure of two groups is easier to read. `levels` selects them:

```python
two = {**frequent, "levels": {"TRT01A": ["Placebo", "High Dose"]}}
safety.plot.dots(adae, "AEDECOD", compare="Placebo", **two)
```

### `measure=`: choose the measure

The default is `"difference"`. The risk ratio is one percent divided by the other, so 2 means
twice as many subjects:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", measure="risk ratio", **two)
```

The odds ratio is the ratio of the odds, the number of subjects with the event divided by the
number without it:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", measure="odds ratio", **two)
```

### `at_least=`: frequent events only

An integer is a number of subjects in at least one group:

```python
safety.plot.dots(
    admh,
    "MHDECOD",
    labels={"MHDECOD": "Disease"},
    levels={"TRT01A": ["Placebo", "High Dose"]},
    compare="Placebo",
    at_least=10,
)
```

### `heading=`: the events below their class

```python
safety.plot.dots(adae, "AEDECOD", heading="AEBODSYS", compare="Placebo", **two)
```

Medications below their class:

```python
safety.plot.dots(
    adcm,
    "CMDECOD",
    heading="CMCLAS",
    at_least="8%",
    labels={"CMDECOD": "Medication"},
)
```

### `sort=`: sort the rows

`"effect"` places the largest difference at the top. It is the default with `compare`.
`"subjects"` sorts by the number of subjects:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", sort="subjects", **two)
```

`"events"` counts all events, including several of one subject:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", sort="events", **two)
```

`"alphabet"` sorts by name:

```python
safety.plot.dots(
    addv, "DVTERM", compare="Placebo", sort="alphabet", labels={"DVTERM": "Deviation"}
)
```

The name of a group sorts by the percent of this group:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", sort="High Dose", **two)
```

The second value of a list is used for ties. A dictionary sets the order for each column, here
the classes by name and the events by number:

```python
safety.plot.dots(
    adae,
    "AEDECOD",
    heading="AEBODSYS",
    compare="Placebo",
    sort={"AEBODSYS": "alphabet", "AEDECOD": ["subjects", "alphabet"]},
    **two,
)
```

`ascending=True` puts the smallest difference at the top:

```python
safety.plot.dots(
    adae, "AEDECOD", compare="Placebo", sort="effect", ascending=True, **two
)
```

With `levels`, you set the order and select the events:

```python
safety.plot.dots(
    adae,
    "AEDECOD",
    where={"TRTEMFL": "Y"},
    levels={
        "TRT01A": ["Placebo", "High Dose"],
        "AEDECOD": ["Nausea", "Vomiting", "Diarrhoea"],
    },
    compare="Placebo",
)
```

### `at_risk=`: events that only some subjects can have

Only men have a prostate, so the percent of this event is calculated for the men:

```python
safety.plot.dots(
    adae,
    "AEDECOD",
    levels={
        "TRT01A": ["Placebo", "High Dose"],
        "AEDECOD": ["Benign prostatic hyperplasia", "Vaginal mycosis", "Dizziness"],
    },
    at_risk={
        "Benign prostatic hyperplasia": {"SEX": "M"},
        "Vaginal mycosis": {"SEX": "F"},
    },
)
```

### `percents=`: print the percentages

Beside the dots. `symbols` gives one group an open circle, so the groups differ without color too:

```python
safety.plot.dots(
    adae,
    "AEDECOD",
    compare="Placebo",
    percents="beside",
    symbols={"Placebo": "circle", "High Dose": "open circle"},
    **two,
)
```

Or as columns with the number of subjects and the percent:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", percents="columns", **two)
```

### `numbers_beside=`: remove the printed effects

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", numbers_beside=False, **two)
```

### `effect_axis=`: settings of the effect axis

`x_axis` changes the axis of the left panel. Both parameters take [the same
values](index.md#x_axis-and-y_axis-label-and-limits):

```python
safety.plot.dots(
    adae,
    "AEDECOD",
    compare="Placebo",
    x_axis={"ticks": "every 10", "max": 40},
    effect_axis={
        "ticks": "every 20",
        "min": -20,
        "max": 40,
        "label": "High dose minus placebo",
    },
    **two,
)
```

### `effect_line=`: the line of no effect

```python
safety.plot.dots(
    adae,
    "AEDECOD",
    compare="Placebo",
    effect_line={"color": "red", "line_type": "dashed"},
    **two,
)
```

### `method=`: the interval method

The default for a difference is the method of Newcombe. The names are the same as in
[`.compare()`](../compare.md):

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", method="wald", **two)
```

### `confidence=`: the confidence level

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", confidence=0.90, **two)
```

### `per_page=`: several pages

By default, a page has at most 20 rows:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", per_page=3, **two)
```

### `symbols=` and `colors=`: the style of the groups

```python
safety.plot.dots(
    adae,
    "AEDECOD",
    compare="Placebo",
    symbols={"Placebo": "diamond", "High Dose": "triangle"},
    colors={"Placebo": "#8A8F98", "High Dose": "#C0392B"},
    **two,
)
```

### Without `ts.subject_data`

`out_of` is the data frame with all subjects. It is required because subjects without an event
are not in `adae`:

```python
ts.plot.dots(
    adae,
    "AEDECOD",
    id="USUBJID",
    by="TRT01A",
    out_of=adsl,
    where={"TRTEMFL": "Y"},
    at_least="15%",
)
```

### Errors

A parameter that requires a comparison:

```{.python .error}
safety.plot.dots(adae, "AEDECOD", method="wald", **two)
```

Without `out_of`, the denominator is unknown:

```{.python .error}
ts.plot.dots(adae.merge(adsl), "AEDECOD", id="USUBJID", by="TRT01A")
```

The value of `compare` must be one of your groups:

```{.python .error}
safety.plot.dots(adae, "AEDECOD", compare="placebo", **two)
```
