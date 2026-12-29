{{signature}}

## See also

| | |
|---|---|
| [`plot.dots`](dots.md) | Adverse events of two groups, with the difference between them |
| [`plot.butterfly`](butterfly.md) | Two groups back to back |
| [`counts`](../counts.md) | The same numbers as a table |
| [Words of all figures](index.md#words-of-all-figures) | Colors, axes, legend and size |
| [Counts and shapes](../../guide/figures/counts.md) | The guide to it |

## Parameters

`data`
:   Your table, from pandas or Polars. There are two kinds:

    - One row for each person, for example with the best response.
    - One row for each event, for example an adverse event. A person with the same event three times
      counts once. Such a table does not know the people without an event, so it also needs all
      patients. [`ts.subject_data`](../subject_data.md) gives them to every figure. Without it,
      write `id=` and `out_of=`.

    After `ts.subject_data`, leave the data out if the column is in the table of the patients:
    `safety.plot.bars("AGEGR1")`.

`column`
:   What is counted. Each value of this column gets its own bars, one for each group in `by=`:
    `"response"`, or `"AEDECOD"` for the names of adverse events. `levels=` sets the order and the
    names of the bars.

`stack`
:   Puts bars on top of each other. You can write:

    - `False`: the bars stand side by side.
    - `True`: one bar for each group, with all values in it, up to 100%. Each person must have one
      value only. It does not go together with `at_least=`, because then parts would be missing.
    - A column, `stack="AESEV"`: each bar is split by how bad the event was, and each person counts
      once, at the worst event. Each group becomes a small figure of its own. Write the order from
      mild to severe in `levels=`, because the last one is the worst.

`stats`
:   What the bars and their numbers show.

    - `"percent"`: the percent of people.
    - `"percent (ci)"`: the percent, and a thin line for its confidence interval. The true percent
      probably lies between the two ends of the line. It needs bars side by side, so it does not
      work with `stack=`.
    - `"n"`: the number of people. Take it only if the groups have about the same size.

`lying`
:   The direction of the bars.

    - `True`: from left to right. Good for long names.
    - `False`: upright.

    If you leave it out, the figure decides. The bars stand upright if all names fit below them.
    With `stack=` and a column they always lie.

`numbers`
:   `True` writes the number at each bar. `False` leaves the numbers out, which helps if there are
    many bars.

`at_least`
:   Leaves out what is rare. A row stays if at least one group reaches the limit.

    - A percent as text: `at_least="5%"`.
    - A number of people: `at_least=10`.

    A note below the figure says what the limit was.

`sort`
:   Which bar comes first.

    - `"subjects"`: what most people have. This is also what you get if you leave it out.
    - `"events"`: what happened most often. One person can have it several times.
    - `"alphabet"`: by name.
    - The name of a group, `sort="High Dose"`: what is most frequent in this group.
    - A column with numbers, `sort="AVALN"`: the lowest number first.
    - A list, `["High Dose", "alphabet"]`: the second rule counts if the first one gives a tie.

    If you write the values of the column in `levels=`, your own order wins and `sort=` changes
    nothing.

`at_risk`
:   Says who can have an event at all. Only these people are then the 100% of this bar. The name of
    the event stands first, then the condition: `at_risk={"Prostatitis": {"SEX": "M"}}`. Write
    the name as in your data, or your own name from `levels=`. The conditions are those of
    [`where=`](../summary.md#parameters).

`percent_of`
:   Who counts as 100%.

    - `"group"`: everybody in the group, also those without an event. This is the usual way.
    - `"any event"`: only people who have at least one row in the data. It answers another question:
      of those with any event, how many had this one?

`confidence`
:   How sure the intervals are, as a number between 0 and 1. `0.90` gives a 90% interval, which is
    shorter. It has an effect only with `stats="percent (ci)"`. The method is Wilson, which also
    works for few people and for percents near 0 or 100.

## Examples

`cancer` has one row for each patient of a cancer trial. These patients are made up. `adsl` and
`adae` are from a public CDISC study: one row for each patient, and one row for each adverse event.
We keep the events that began after the first dose.

```python
import pandas as pd
import tabular_summary as ts

cancer = pd.read_csv("data/cancer_adsl.csv")
adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adae = adae[adae["TRTEMFL"] == "Y"]
```

### The percent of each group

`BOR` is the best response of the tumor to the treatment. You can leave out `column=`, as the next
examples do.

```python
ts.plot.bars(cancer, column="BOR", by="TRT01P")
```

### `levels=`: the order of the bars

Without `levels=` the most frequent value comes first. Name the values, and they keep your order. A
dictionary gives them new names too.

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

### `stats=`: percent, interval or number

`"percent (ci)"` adds an interval. It shows how exact the percent is.

```python
trial.plot.bars("BOR", stats="percent (ci)")
```

`"n"` shows how many patients there are:

```python
trial.plot.bars("BOR", stats="n")
```

### `confidence=`: another interval

An interval of 90% is shorter than the usual one of 95%.

```python
trial.plot.bars("BOR", stats="percent (ci)", confidence=0.9)
```

### `numbers=False`: bars without numbers

```python
trial.plot.bars("BOR", numbers=False)
```

### `stack=True`: one bar for each group

The parts of a group make one bar, up to 100%.

```python
trial.plot.bars("BOR", stack=True)
```

### `stack=` with a column: how bad was it?

Now each bar shows an adverse event, and the colors show its severity. A patient counts once, at the
worst severity. `levels=` says the order from mild to severe.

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

### `at_least=`: only what is frequent

A percent. One group must reach it, not all of them:

```python
safety.plot.bars(adae, "AEDECOD", at_least="15%")
```

Or a number of patients:

```python
safety.plot.bars(adae, "AEDECOD", at_least=15)
```

### `lying=`: upright or from left to right

`True` lays the bars down:

```python
trial.plot.bars("BOR", lying=True)
```

Many bars or long names lie by themselves. `False` makes them upright:

```python
safety.plot.bars(adae, "AEDECOD", at_least="10%", lying=False)
```

### `sort=`: which bar comes first

`"subjects"` is what you get if you write nothing: what most patients had comes first. `"events"`
counts every event, so a patient with three headaches counts three times.

```python
safety.plot.bars(adae, "AEDECOD", at_least="12%", sort="events")
```

`"alphabet"` sorts by name:

```python
safety.plot.bars(adae, "AEDECOD", at_least="12%", sort="alphabet")
```

The name of a group puts first what was most frequent there:

```python
safety.plot.bars(adae, "AEDECOD", at_least="12%", sort="Placebo")
```

### `at_risk=`: who can have it

Only men have a prostate. Without `at_risk=` the percent would count the women too, and would be too
small.

```python
safety.plot.bars(
    adae,
    "AEDECOD",
    where={"AEDECOD": ["Benign prostatic hyperplasia", "Hyperhidrosis", "Headache"]},
    at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}},
)
```

### `percent_of=`: what 100% is

100% is the whole group, `"group"`, if you write nothing. With `"any event"` it is only the patients
with a row in the table of events. The legend shows how many that are. Here: of those who took
another medicine, how many took which kind?

```python
adcm = pd.read_csv("data/adcm.csv")
safety.plot.bars(
    adcm,
    "CMCLAS",
    percent_of="any event",
    at_least="10%",
    labels={"CMCLAS": "Kind of medicine"},
)
```

### `panels=`: a small figure for each value

Below the title of each small figure stands how many patients each group has there.

```python
trial.plot.bars("BOR", panels="STAGE", labels={"STAGE": "Stage"})
```

### `colors=` and `y_lines=`: your own look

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

### When something is wrong

An interval belongs to one bar, so it does not go together with parts in one bar:

```{.python .error}
trial.plot.bars("BOR", stack=True, stats="percent (ci)")
```

`stack=True` needs one value for each patient. A patient can have several adverse events, and the
parts would not make 100%:

```{.python .error}
safety.plot.bars(adae, "AEDECOD", stack=True)
```
