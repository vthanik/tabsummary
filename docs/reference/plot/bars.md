{{signature}}

## See also

| | |
|---|---|
| [`plot.dots`](dots.md) | Percents of the groups, with the difference between them |
| [`plot.butterfly`](butterfly.md) | Bars of two groups back to back |
| [`counts`](../counts.md) | Number of subjects with an event |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Counts and distributions](../../guide/figures/counts.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject, such as the best response, or one row for each event,
    such as an adverse event. A subject with the same event several times is counted once. For
    events, the figure also needs all subjects, from [`ts.subject_data`](../subject_data.md) or with
    `id` and `out_of`.

    After `ts.subject_data`, you can leave it out if the column is in the data frame of the
    subjects, for example `safety.plot.bars("AGEGR1")` for the age groups.

`column`
:   Column to count, for example `"BOR"`, the best response, or `"AEDECOD"`, the name of the adverse
    event. Each value has a bar for each group in `by`. Order and names come from `levels`.

`stack`
:   Stacks the bars.

    - `False`: bars side by side.
    - `True`: one bar for each group, with all categories up to 100%. Each subject must have one
      value. Not available with `at_least`.
    - A column that divides each bar, for example `"AESEV"`, the severity of the event. Each group has
      its own panel. A subject is counted once, at the worst event. Set the order in `levels`, from
      mild to severe.

`beside`
:   If `True`, bars divided by a column in `stack` stand side by side, one for each group, in a
    single panel. Each group keeps its color, and its parts are lighter or darker: from the full color
    to white, or for levels of severity from light to the full color.

`stats`
:   What the bars and their numbers show.

    - `"percent"`: percent of subjects.
    - `"percent (ci)"`: percent with its confidence interval. Not available with `stack`.
    - `"n"`: number of subjects.

`lying`
:   Direction of the bars. `True`: horizontal, for long names. `False`: vertical. Default: vertical
    if all names fit, and horizontal if `stack` is a column and `beside` is not set.

`numbers`
:   If `True`, prints the number at each bar.

`at_least`
:   Shows only events that reach this frequency in at least one group: a percent, `at_least="5%"`,
    or a number of subjects, `at_least=10`. Default: all events. A note states the limit.

`sort`
:   Order of the bars. If you list the values of the column in `levels`, that order is used and
    `sort` has no effect.

    - `"subjects"`: most subjects first. This is the default.
    - `"events"`: most rows first. A subject can count several times.
    - `"alphabet"`: alphabetical.
    - The name of one of your groups, for example `"High Dose"`: the highest percent in this group
      first.
    - The name of a numeric column of your data, for example `"AVALN"` with the code number of each
      response: the smallest value first.
    - A list of these, for example `["High Dose", "alphabet"]`: the second rule breaks ties of the first.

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

    - `"group"`: all subjects of the group, also those without an event.
    - `"any event"`: the subjects of the group with at least one row in the data.
    - A column of the subjects, for example `"STAGE"`, the stage of the disease: the subjects of the
      group with the same value in it, so that each bar has its own 100%.

`percent_ci`
:   Method for the confidence interval of `stats="percent (ci)"`, with the same choices as in the
    tables: `"wilson"` (default), `"wilson corrected"`, `"exact"`, `"jeffreys"`, `"agresti-coull"`,
    `"wald"`, `"wald corrected"`, `"mid-p"` or `"blaker"`.

`confidence`
:   Confidence level, between 0 and 1: `confidence=0.90` gives 90% intervals. It applies to
    `stats="percent (ci)"`.

## Examples

`cancer` is a simulated cancer trial with one row for each subject. `adsl` and `adae` come from
a public CDISC study, with one row for each subject and one row for each adverse event. Only
events that began after the first dose are used.

```python
import pandas as pd
import tabsummary as ts

cancer = pd.read_csv("data/cancer_adsl.csv")
adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adae = adae[adae["TRTEMFL"] == "Y"]
```

### The percent of each group

`BOR` is the best response of the tumor. `column` is the second parameter, so its name can be
left out, as in the next examples.

```python
ts.plot.bars(cancer, column="BOR", by="TRT01P")
```

### `levels=`: the order of the bars

By default, the most frequent value comes first. A list sets the order, and a dictionary also
the names.

```python
trial = ts.subject_data(
    cancer,
    id="USUBJID",
    by="TRT01P",
    levels={
        "TRT01P": ["Chemotherapy", "New drug"],
        "BOR": {
            "Complete response": "CR",
            "Partial response": "PR",
            "Stable disease": "SD",
            "Progression": "PD",
            "Not evaluable": "NE",
        },
    },
    labels={"BOR": "Best response", "TRT01P": "Treatment"},
)
trial.plot.bars("BOR")
```

### `stats=`: choose the statistic

`"percent (ci)"` adds the confidence interval of the percent.

```python
trial.plot.bars("BOR", stats="percent (ci)")
```

`"n"` shows the number of subjects:

```python
trial.plot.bars("BOR", stats="n")
```

### `confidence=`: the confidence level

A 90% interval is narrower than the default of 95%.

```python
trial.plot.bars("BOR", stats="percent (ci)", confidence=0.9)
```

### `numbers=False`: remove the numbers

```python
trial.plot.bars("BOR", numbers=False)
```

### `stack=True`: stacked bars

The categories of a group form one bar that adds up to 100%.

```python
trial.plot.bars("BOR", stack=True)
```

### `stack=` with a column: stack by severity

Here, each bar is an adverse event, and the colors show the severity. A subject is counted once,
at the worst severity. `levels` sets the order from mild to severe.

```python
order = ["Placebo", "Low Dose", "High Dose"]
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": order},
    labels={"AEDECOD": "Adverse event", "AESEV": "Severity", "TRT01A": "Treatment"},
)
safety.plot.bars(
    adae,
    "AEDECOD",
    stack="AESEV",
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    at_least="15%",
)
```

### `beside=True`: side by side and stacked

Each group has its own bar, and each bar is divided by the column in `stack`:

```python
safety.plot.bars(
    adae,
    "AEDECOD",
    stack="AESEV",
    beside=True,
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    at_least="15%",
)
```

### `numbers_below=`: rows of numbers below the bars

One row for each group, below upright bars. The texts are patterns as in a table, made of `n`,
`N` and `percent`:

```python
trial.plot.bars("BOR", numbers_below="n/N", numbers=False)
```

### `percent_ci=`: the method of the interval

```python
trial.plot.bars("BOR", stats="percent (ci)", percent_ci="exact")
```

### `at_least=`: frequent categories only

A percent that at least one group must reach:

```python
safety.plot.bars(adae, "AEDECOD", at_least="15%")
```

An integer is a number of subjects:

```python
safety.plot.bars(adae, "AEDECOD", at_least=15)
```

### `lying=`: the direction of the bars

`True` draws horizontal bars:

```python
trial.plot.bars("BOR", lying=True)
```

Bars are horizontal by default if there are many of them or if the names are long. `False` makes
them vertical:

```python
safety.plot.bars(adae, "AEDECOD", at_least="10%", lying=False)
```

### `sort=`: sort the bars

The default is `"subjects"`, the number of subjects with the event. `"events"` counts all
events, so a subject with three headaches is counted three times.

```python
safety.plot.bars(adae, "AEDECOD", at_least="12%", sort="events")
```

`"alphabet"` sorts by name:

```python
safety.plot.bars(adae, "AEDECOD", at_least="12%", sort="alphabet")
```

The name of a group sorts by this group:

```python
safety.plot.bars(adae, "AEDECOD", at_least="12%", sort="Placebo")
```

`ascending=True` puts the smallest number first:

```python
safety.plot.bars(adae, "AEDECOD", at_least="12%", sort="Placebo", ascending=True)
```

### `at_risk=`: events that only some subjects can have

Only men have a prostate. Without `at_risk`, the denominator would include the women, and the
percent would be too small.

```python
safety.plot.bars(
    adae,
    "AEDECOD",
    where={"AEDECOD": ["Benign prostatic hyperplasia", "Hyperhidrosis", "Headache"]},
    at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}},
)
```

### `percent_of=`: choose the denominator

By default, the denominator is `"group"`, the whole group. With `"any event"`, it is the number
of subjects with at least one row in the data frame of events, as shown in the legend. The
figure answers the question which medications were taken by those who took any:

```python
adcm = pd.read_csv("data/adcm.csv")
safety.plot.bars(
    adcm,
    "CMCLAS",
    percent_of="any event",
    at_least="10%",
    labels={"CMCLAS": "Type of medication"},
)
```

With a column, each bar has its own denominator. The next figure shows the response rate in each
stage of the disease. The data are the subjects with a response, and `percent_of="STAGE"` divides
them by all subjects of the group in this stage:

```python
response = cancer[cancer["BOR"].isin(["CR", "PR"])]
trial.plot.bars(
    response,
    "STAGE",
    percent_of="STAGE",
    levels={"STAGE": ["III", "IV"]},
    labels={"STAGE": "Stage"},
    y_axis={"label": "Response rate (%)"},
)
```

### `panels=`: one panel for each value

The title of each panel includes the number of subjects in each group.

```python
trial.plot.bars("BOR", panels="STAGE", labels={"STAGE": "Stage"})
```

### `colors=` and `y_lines=`: change the style

```python
trial.plot.bars(
    "STAGE",
    lying=False,
    colors={"Chemotherapy": "#9aa5b1", "New drug": "#1b3f7a"},
    y_axis={"max": 100, "ticks": "every 25"},
    y_lines={50: "Half of the patients"},
    labels={"STAGE": "Stage"},
)
```

### Errors

Intervals cannot be combined with stacked bars:

```{.python .error}
trial.plot.bars("BOR", stack=True, stats="percent (ci)")
```

`stack=True` requires a single value for each subject. A subject can have several adverse
events, so the parts would not add up to 100%:

```{.python .error}
safety.plot.bars(adae, "AEDECOD", stack=True)
```
