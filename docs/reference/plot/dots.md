{{signature}}

## See also

| | |
|---|---|
| [`counts`](../counts.md) | The same numbers as a table |
| [`plot.volcano`](volcano.md) | All adverse events at once |
| [`plot.butterfly`](butterfly.md) | Two groups back to back |
| [`plot.forest`](forest.md) | Estimates of any kind with their intervals |
| [How large is the difference?](../../guide/figures/effects.md) | The guide to it |

## Parameters

`data`
:   The adverse events, from pandas or Polars, with one row for each event. A patient with several
    rows counts once. Patients with no event are not in this table. That is why the figure also
    needs the table of all patients: from `ts.subject_data`, or with `out_of=`.

`column`
:   The column with the name of the event: `"AEDECOD"`. Each of its values becomes one row of the
    figure.

`compare`
:   The group that the others are compared with: `compare="Placebo"`. The figure then gets a second
    part at the right, with the difference of each other group and its interval. If you leave it
    out, only the percents are drawn. `measure=`, `effect_axis=`, `method=` and `confidence=` need
    `compare=`, and `numbers_beside=` has an effect only with it.

`measure`
:   How two groups are compared.

    - `"difference"`: one percent minus the other. 30% against 10% is 20 percentage points. This is
      what you get.
    - `"risk ratio"`: one percent divided by the other. 30% against 10% is 3.
    - `"odds ratio"`: the odds are the patients with the event divided by those without it, and the
      ratio divides the odds of the two groups. 30% against 10% is 3.9. For rare events it is close
      to the risk ratio.

    A ratio has a log axis. If nobody in one group had the event, there is no ratio, and a
    difference is the better choice.

`heading`
:   A column with the class of the event: `heading="AEBODSYS"`. Each class is a bold line with its
    events below it. The order of `sort=` then holds inside each class. If you leave it out, all
    events stand in one list.

`at_least`
:   Leaves out the rare events.

    - A percent as a text: `at_least="5%"`. An event stays if at least 5% of one group had it.
    - A whole number: `at_least=10`. It stays if at least 10 patients of one group had it.

    One group is enough, so an event that is frequent only with the new drug is shown. If you leave
    it out, all events are shown. A note below the figure says what you chose.

`sort`
:   Which event stands on top.

    - `"effect"`: the largest difference or ratio. You get it if you write `compare=`.
    - `"subjects"`: the event that most patients had. You get it without `compare=`.
    - `"events"`: the event with the most rows. A patient with three headaches counts three times.
    - `"alphabet"`: by name.
    - The name of a group, `sort="High Dose"`: by the percent in this group.
    - A list, `sort=["High Dose", "alphabet"]`: where the first gives the same number, the second
      decides. `"effect"` stands alone, without a list.
    - A dictionary, if you have `heading=`: `{"AEBODSYS": "alphabet", "AEDECOD": "subjects"}` sorts
      the classes by name and the events by number.

    For your own order do not use `sort=`. Name the events in `levels=`,
    `{"AEDECOD": ["Nausea", "Vomiting"]}`. Only these are then shown.

`at_risk`
:   Who can have the event at all. The name of the event stands first, then the condition:
    `at_risk={"Prostate cancer": {"SEX": "M"}}`. The percent of this event is then out of the men,
    not out of all patients. The condition is a column of the patients, written as in `where=`. All
    other events stay out of everybody.

`numbers_beside`
:   The differences and their intervals also stand as numbers at the right. `False` leaves them out,
    so that the figure is less wide.

`effect_axis`
:   The axis of the part at the right. It takes the same dictionary as `x_axis=`, for example
    `{"ticks": "every 20", "min": -20, "max": 40, "label": "High dose minus placebo"}`. [All
    words](index.md#x_axis-and-y_axis-the-axes). `x_axis=` is the axis of the percents at the left.
    `effect_axis=` needs `compare=`.

`method`
:   How the interval at the right is made. The estimate does not change. Which words you can write
    depends on `measure=`:

    - `"difference"`: `"newcombe"` is what you get, and it works well for rare events. Others are
      `"newcombe corrected"`, `"miettinen-nurminen"`, `"mee"`, `"wald"`, `"wald corrected"`,
      `"agresti-caffo"`, `"hauck-anderson"`, `"exact"` and `"exact plain"`.
    - `"risk ratio"`: `"log"` is what you get. Others are `"miettinen-nurminen"` and `"koopman"`.
    - `"odds ratio"`: `"log"` is what you get. Others are `"exact"`, `"mid-p"` and
      `"miettinen-nurminen"`.

    Take the one that your study plan names. [The same words in a
    table](../compare.md#method-the-method-of-the-interval).

`confidence`
:   How sure the intervals are, as a number between 0 and 1. `0.90` gives 90% intervals.

`per_page`
:   How many events stand on one page: `per_page=15`. The rest goes on the next page, with the same
    axes. If you leave it out, a page has at most 20, and fewer if you have three groups or more.
    The events are then spread evenly, so that no page is nearly empty.

## Examples

The data are from a public CDISC study: `adsl` has one row for each patient, `adae` one row for each
adverse event. `TRTEMFL` is "Y" for events that began under the treatment.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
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

`at_least=` keeps only the events that enough patients had. A patient with several rashes counts
once:

```python
safety.plot.dots(adae, "AEDECOD", where={"TRTEMFL": "Y"}, at_least="12%")
```

### `column=`: another column

`AEBODSYS` is the class of each event, such as all events of the skin. A patient counts once in each
class:

```python
safety.plot.dots(
    adae,
    column="AEBODSYS",
    where={"TRTEMFL": "Y"},
    at_least="20%",
    labels={"AEBODSYS": "Class"},
)
```

### `compare=`: the difference to one group

At the right stands the percent of each group minus the percent with placebo, with its 95% interval.
The largest difference stands on top:

```python
frequent = {"where": {"TRTEMFL": "Y"}, "at_least": "12%"}
safety.plot.dots(adae, "AEDECOD", compare="Placebo", **frequent)
```

With two groups the figure is easier to read. `levels=` chooses them:

```python
two = {**frequent, "levels": {"TRT01A": ["Placebo", "High Dose"]}}
safety.plot.dots(adae, "AEDECOD", compare="Placebo", **two)
```

### `measure=`: a ratio and not a difference

`"difference"` is one percent minus the other, and you get it if you write nothing. The risk ratio
is one percent divided by the other. 2 means twice as many patients:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", measure="risk ratio", **two)
```

The odds ratio takes the patients with the event divided by those without it:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", measure="odds ratio", **two)
```

### `at_least=`: a percent or a number of patients

A number means so many patients in one group:

```python
safety.plot.dots(
    adae,
    "AEDECOD",
    where={"TRTEMFL": "Y"},
    levels={"TRT01A": ["Placebo", "High Dose"]},
    compare="Placebo",
    at_least=10,
)
```

### `heading=`: the events below their class

```python
safety.plot.dots(adae, "AEDECOD", heading="AEBODSYS", compare="Placebo", **two)
```

### `sort=`: another order

`"effect"` puts the largest difference on top. You get it with `compare=` if you write nothing.
`"subjects"` puts the event that most patients had on top:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", sort="subjects", **two)
```

`"events"` counts every event, also several of one patient:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", sort="events", **two)
```

`"alphabet"` sorts by name:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", sort="alphabet", **two)
```

The name of a group sorts by the percent of this group:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", sort="High Dose", **two)
```

A list has a second order for events with the same number. A dictionary has an order for each
column, here the classes by name and the events by number:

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

Your own order, and only these events, with `levels=`:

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

### `at_risk=`: events that only some patients can have

Only men have a prostate. The percent of this event is then out of the men:

```python
safety.plot.dots(
    adae,
    "AEDECOD",
    levels={
        "TRT01A": ["Placebo", "High Dose"],
        "AEDECOD": ["Benign prostatic hyperplasia", "Pelvic pain", "Dizziness"],
    },
    at_risk={
        "Benign prostatic hyperplasia": {"SEX": "M"},
        "Pelvic pain": {"SEX": "F"},
    },
)
```

### `numbers_beside=`: without the printed effects

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", numbers_beside=False, **two)
```

### `effect_axis=`: the axis at the right

`x_axis=` is the axis at the left. Both take [the same words](index.md#x_axis-and-y_axis-the-axes):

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

### `method=`: how the interval is made

For a difference you get Newcombe's method. The names are those of [`.compare()`](../compare.md):

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", method="wald", **two)
```

### `confidence=`: another width of the interval

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", confidence=0.90, **two)
```

### `per_page=`: so many events on each page

If you write nothing, a page has at most 20:

```python
safety.plot.dots(adae, "AEDECOD", compare="Placebo", per_page=3, **two)
```

### `symbols=` and `colors=`: how the groups look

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

`out_of=` is the table with all patients. It is needed, because a patient without an event is not in
`adae`:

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

### When something is wrong

A word about the comparison needs one:

```{.python .error}
safety.plot.dots(adae, "AEDECOD", method="wald", **two)
```

Without `out_of=` nobody knows what 100% is:

```{.python .error}
ts.plot.dots(adae.merge(adsl), "AEDECOD", id="USUBJID", by="TRT01A")
```

The name after `compare=` must be one of your groups:

```{.python .error}
safety.plot.dots(adae, "AEDECOD", compare="placebo", **two)
```
