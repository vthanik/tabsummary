{{signature}}

## See also

| | |
|---|---|
| [`counts`](../counts.md) | Number of subjects with an event |
| [`plot.dots`](dots.md) | Percents of the groups, with the difference between them |
| [`plot.bars`](bars.md) | Percent of subjects in each category, as bars |
| [Size of an effect](../../guide/figures/effects.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each event. A subject with several rows is counted once. Subjects
    without an event are not in it, so the figure also needs all subjects, from `ts.subject_data` or
    `out_of`.

    After `ts.subject_data`, you can leave it out to count a column of the subjects themselves.

`column`
:   Column to count, for example `"AEDECOD"`, the name of the adverse event, or a column of the
    subjects such as `"AGEGR1"`, the age group. Each value becomes a row. Empty cells have the row
    [`Missing`](bars.md#missing-values).

`stack`
:   Column with the severity of the event: `stack="AESEV"`. Each bar is divided from mild, in the
    middle, to severe, at the end. A subject with several events of the same kind is counted once,
    at the worst, so the length of the bar does not change.

    The order of mild, moderate, severe, life-threatening and fatal is known, and so is that of
    `Grade 1` to `Grade 5`. For other values, set it in `levels`, from mild to severe, for example
    `levels={"PAIN": ["a little", "much"]}`. With `stack`, `colors` refers to these values, not to the
    groups.

`stats`
:   Length of the bars.

    - `"percent"`: percent of the subjects of the group.
    - `"n"`: number of subjects.

`numbers`
:   If `True`, prints the percent or the number at the end of each bar.

`at_least`
:   Shows only events that reach this frequency in at least one group: a percent, `at_least="5%"`,
    or a number of subjects, `at_least=10`. Default: all events. A note states the limit.

`sort`
:   Order of the events, from top to bottom.

    - `"subjects"`: most subjects first. This is the default.
    - `"events"`: most rows first. A subject can count several times.
    - `"alphabet"`: alphabetical.
    - The name of one of your groups, for example `"Placebo"`: the highest percent in this group first.
    - The name of a numeric column of your data: the smallest value first.
    - A list of these, for example `["Placebo", "alphabet"]`: the second rule breaks ties of the first.

    For your own selection and order, list the events in `levels` instead: `{"AEDECOD": ["Nausea",
    "Vomiting"]}`.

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

`per_page`
:   Maximum number of events on a page: `per_page=15`. The others continue on the next page with the
    same axes. Default: 20. The events are distributed evenly over the pages.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, and `adae` one row
for each adverse event. `TRTEMFL` is `Y` for events that began on treatment. `adcm` contains the medications
and `admh` the medical history.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adcm = pd.read_csv("data/adcm.csv")
admh = pd.read_csv("data/admh.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "High Dose"]},
    labels={"AEDECOD": "Adverse event", "AESEV": "Severity"},
)
```

### Two groups back to back

Both sides have the same scale. A subject with several events of the same name is counted once.
`at_least` selects the more frequent events:

```python
began = {"TRTEMFL": "Y"}
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%")
```

### `column=`: another column

`AEBODSYS` is the system organ class of each event. A subject is counted once in each class:

```python
safety.plot.butterfly(
    adae,
    column="AEBODSYS",
    where=began,
    at_least="10%",
    labels={"AEBODSYS": "System organ class"},
)
```

Other events work in the same way, here the medication classes:

```python
safety.plot.butterfly(adcm, "CMCLAS", labels={"CMCLAS": "Medication class"})
```

### `stack=`: stack by severity

Each subject is counted once, at the worst severity. The usual order from mild to severe is
recognized:

```python
safety.plot.butterfly(
    adae,
    "AEDECOD",
    where=began,
    at_least="10%",
    stack="AESEV",
)
```

`levels` sets new names:

```python
severity = {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}
safety.plot.butterfly(
    adae,
    "AEDECOD",
    where=began,
    at_least="10%",
    stack="AESEV",
    levels={"AESEV": severity},
)
```

### `stats=`: show counts

The default is `"percent"`. `"n"` shows the number of subjects:

```python
safety.plot.butterfly(
    admh, "MHDECOD", at_least="15%", stats="n", labels={"MHDECOD": "Disease"}
)
```

### `numbers=`: remove the numbers

```python
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%", numbers=False)
```

### `at_least=`: frequent events only

An integer is a number of subjects in at least one group:

```python
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least=10)
```

### `sort=`: sort the rows

The default is `"subjects"`, the number of subjects with the event. `"events"` counts all
events, including several of one subject:

```python
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%", sort="events")
```

`"alphabet"` sorts by name:

```python
safety.plot.butterfly(
    adcm, "CMCLAS", sort="alphabet", labels={"CMCLAS": "Medication class"}
)
```

The name of a group sorts by this group:

```python
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%", sort="Placebo")
```

The second value of a list is used for ties:

```python
order = ["Placebo", "alphabet"]
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%", sort=order)
```

`ascending=True` puts the smallest number at the top. With a list in `sort`, write a list here too:

```python
safety.plot.butterfly(
    adae,
    "AEDECOD",
    where=began,
    at_least="10%",
    sort=["Placebo", "alphabet"],
    ascending=[True, True],
)
```

With `levels`, you set the order and select the events:

```python
stomach = ["Nausea", "Vomiting", "Diarrhoea"]
safety.plot.butterfly(adae, "AEDECOD", where=began, levels={"AEDECOD": stomach})
```

### `at_risk=`: events that only some subjects can have

Only men have a prostate, so the percent of this event is calculated for the men:

```python
safety.plot.butterfly(
    adae,
    "AEDECOD",
    levels={"AEDECOD": ["Benign prostatic hyperplasia", "Vaginal mycosis", "Dizziness"]},
    at_risk={
        "Benign prostatic hyperplasia": {"SEX": "M"},
        "Vaginal mycosis": {"SEX": "F"},
    },
)
```

### `per_page=`: several pages

By default, a page has at most 20 rows:

```python
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%", per_page=6)
```

### Three groups: combine or choose

The figure has two sides. With three groups, combine two of them in `levels`. The key is the new
name, and the value the groups in the data:

```python
combined = {"TRT01A": {"Placebo": "Placebo", "Any dose": ["Low Dose", "High Dose"]}}
safety.plot.butterfly(
    adae, "AEDECOD", where={"TRTEMFL": "Y"}, levels=combined, at_least="10%"
)
```

To compare two of the three groups, name only these: `levels={"TRT01A": ["Placebo", "High Dose"]}`.
`pool` and `total` add a group, so they are not possible here.

### Data with one row for each subject

The figure can also show the subjects themselves, here their age and sex:

```python
safety.plot.butterfly(
    "AGEGR1", by="SEX", levels={"SEX": {"Women": "F", "Men": "M"}}, stats="n"
)
```

### `x_axis=` and `colors=`

```python
safety.plot.butterfly(
    adae,
    "AEDECOD",
    where=began,
    at_least="10%",
    x_axis={"ticks": "every 10", "max": 40},
    colors={"Placebo": "#BFC5CC", "High Dose": "#C0392B"},
)
```

### Errors

The figure has two sides, so it requires exactly two groups:

```{.python .error}
three = {"TRT01A": ["Placebo", "Low Dose", "High Dose"]}
safety.plot.butterfly(adae, "AEDECOD", levels=three)
```

The bars start at 0, because their length shows the value:

```{.python .error}
safety.plot.butterfly(adae, "AEDECOD", at_least="10%", x_axis={"min": 5})
```
