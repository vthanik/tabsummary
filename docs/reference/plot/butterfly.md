{{signature}}

## See also

| | |
|---|---|
| [`counts`](../counts.md) | The same numbers as a table |
| [`plot.dots`](dots.md) | The percents with the difference and its interval |
| [`plot.bars`](bars.md) | Bars for any number of groups |
| [How large is the difference?](../../guide/figures/effects.md) | The guide to it |

## Parameters

`data`
:   What you count, from pandas or Polars. For adverse events it has one row for each event, and a
    patient with several rows counts once. Patients with no event are not in this table. That is why
    the figure also needs the table of all patients: from `ts.subject_data`, or with `out_of=`.

    After `ts.subject_data` you can leave it out and count a column of the patients themselves.

`column`
:   The column that is counted: `"AEDECOD"`, or a column of the patients such as `"AGEGR1"`. Each of
    its values becomes one row of the figure.

`stack`
:   A column that says how bad each event was: `stack="AESEV"`. Each bar is then cut into parts,
    from mild at the middle to severe at the end. A patient with several events of one kind counts
    once, at the worst of them, so the whole bar stays as long as before.

    The order of mild, moderate, severe, life-threatening and fatal is known, and of "Grade 1" to
    "Grade 5". They have the same colors in all figures. For other texts write the order from mild
    to severe: `levels={"PAIN": ["a little", "much"]}`. In `colors=` you then name these values and
    not the groups.

`stats`
:   What the length of a bar means.

    - `"percent"`: the percent of the patients in the group. You get it if you write nothing. It is
      the fair one if the two groups have different sizes.
    - `"n"`: the number of patients.

`numbers`
:   The percent or the number stands at the end of each bar. `False` leaves it out.

`at_least`
:   Leaves out the rare events.

    - A percent as a text: `at_least="5%"`. An event stays if at least 5% of one group had it.
    - A whole number: `at_least=10`. It stays if at least 10 patients of one group had it.

    One group is enough, so an event that is frequent only with the new drug is shown. If you leave
    it out, all events are shown. A note below the figure says what you chose.

`sort`
:   Which event stands on top.

    - `"subjects"`: the event that most patients had. You get it if you write nothing.
    - `"events"`: the event with the most rows. A patient with three headaches counts three times.
    - `"alphabet"`: by name.
    - The name of a group, `sort="Placebo"`: by this group.
    - A list, `sort=["Placebo", "alphabet"]`: where the first gives the same number, the second
      decides.

    For your own order do not use `sort=`. Name the events in `levels=`,
    `{"AEDECOD": ["Nausea", "Vomiting"]}`. Only these are then shown.

`at_risk`
:   Who can have the event at all. The name of the event stands first, then the condition:
    `at_risk={"Prostate cancer": {"SEX": "M"}}`. The percent of this event is then out of the men,
    not out of all patients. The condition is a column of the patients, written as in `where=`. All
    other events stay out of everybody.

`per_page`
:   How many events stand on one page: `per_page=15`. The rest goes on the next page, with the same
    axes. If you leave it out, a page has at most 20, and the events are spread evenly, so that no
    page is nearly empty.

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
    levels={"TRT01A": ["Placebo", "High Dose"]},
    labels={"AEDECOD": "Adverse event", "AESEV": "Severity"},
)
```

### Two groups back to back

Both sides have the same scale. A patient with several rashes counts once. `at_least=` keeps only
the events that enough patients had:

```python
began = {"TRTEMFL": "Y"}
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%")
```

### `column=`: another column

`AEBODSYS` is the class of each event, such as all events of the skin. A patient counts once in each
class:

```python
safety.plot.butterfly(
    adae,
    column="AEBODSYS",
    where=began,
    at_least="10%",
    labels={"AEBODSYS": "Class"},
)
```

### `stack=`: how bad the events were

Each patient counts once, at the worst severity. The order from mild to severe is known:

```python
safety.plot.butterfly(
    adae,
    "AEDECOD",
    where=began,
    at_least="10%",
    stack="AESEV",
)
```

`levels=` gives new names:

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

### `stats=`: the number of patients

`"percent"` is what you get if you write nothing. `"n"` shows how many patients:

```python
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%", stats="n")
```

### `numbers=`: without the numbers at the bars

```python
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%", numbers=False)
```

### `at_least=`: a percent or a number of patients

A number means so many patients in one group:

```python
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least=10)
```

### `sort=`: another order

`"subjects"` puts the event that most patients had on top, and you get it if you write nothing.
`"events"` counts every event, also several of one patient:

```python
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%", sort="events")
```

`"alphabet"` sorts by name:

```python
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%", sort="alphabet")
```

The name of a group sorts by this group:

```python
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%", sort="Placebo")
```

A list has a second order for events with the same number:

```python
order = ["Placebo", "alphabet"]
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%", sort=order)
```

Your own order, and only these events, with `levels=`:

```python
stomach = ["Nausea", "Vomiting", "Diarrhoea"]
safety.plot.butterfly(adae, "AEDECOD", where=began, levels={"AEDECOD": stomach})
```

### `at_risk=`: events that only some patients can have

Only men have a prostate. The percent of this event is then out of the men:

```python
safety.plot.butterfly(
    adae,
    "AEDECOD",
    levels={"AEDECOD": ["Benign prostatic hyperplasia", "Pelvic pain", "Dizziness"]},
    at_risk={
        "Benign prostatic hyperplasia": {"SEX": "M"},
        "Pelvic pain": {"SEX": "F"},
    },
)
```

### `per_page=`: so many events on each page

If you write nothing, a page has at most 20:

```python
safety.plot.butterfly(adae, "AEDECOD", where=began, at_least="10%", per_page=6)
```

### One row for each patient

It also works for the patients themselves, here for their age and sex:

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

### When something is wrong

There are two sides, so there must be two groups:

```{.python .error}
three = {"TRT01A": ["Placebo", "Low Dose", "High Dose"]}
safety.plot.butterfly(adae, "AEDECOD", levels=three)
```

Bars start at 0, else their lengths would not be true:

```{.python .error}
safety.plot.butterfly(adae, "AEDECOD", at_least="10%", x_axis={"min": 5})
```
