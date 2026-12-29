{{signature}}

## See also

| | |
|---|---|
| [`plot.dots`](dots.md) | The most frequent events, with intervals |
| [`plot.butterfly`](butterfly.md) | Two groups back to back |
| [`counts`](../counts.md) | The numbers as a table |
| [How large is the difference?](../../guide/figures/effects.md) | The guide to it |

## Parameters

`data`
:   The adverse events, from pandas or Polars, with one row for each event. A patient with several
    rows counts once. Patients with no event are not in this table. That is why the figure also
    needs the table of all patients: from `ts.subject_data`, or with `out_of=`.

`column`
:   The column with the name of the event: `"AEDECOD"`. Each of its values becomes one point.

`compare`
:   The group that the others are compared with: `compare="Placebo"`. You must write it. Points at
    the right are events that were more frequent than in this group. With three groups each of the
    other two gets its own color and symbol.

`measure`
:   How two groups are compared.

    - `"difference"`: one percent minus the other. 30% against 10% is 20 percentage points. This is
      what you get.
    - `"risk ratio"`: one percent divided by the other. 30% against 10% is 3.
    - `"odds ratio"`: the odds are the patients with the event divided by those without it, and the
      ratio divides the odds of the two groups. 30% against 10% is 3.9. For rare events it is close
      to the risk ratio.

    A ratio has a log axis. If nobody in one group had the event, an arrow stands at the edge.

`test`
:   Where the p value comes from.

    - `"fisher"`: Fisher's exact test. It is right for rare events too, and most adverse events are
      rare. This is what you get.
    - `"chi-square"`: the chi-square test. It needs more patients, about 5 or more expected in each
      cell. A note counts the events where there are fewer.

    The p values are not corrected for the many events that you test at once.

`p_line`
:   The p value at which the dashed line stands. The points above it are full, those below it are
    empty.

    - A number between 0 and 1: `p_line=0.01`. You get 0.05.
    - `None`: no line, and all points are full.

`named`
:   Which points get the name of their event.

    - A number: `named=5` names the 5 points with the smallest p values. Only points above the line
      of `p_line=` get a name. You get 10. With `panels=` it is so many in each small figure.
    - `0`: no names.
    - A list, `named=["Dizziness", "Nausea"]`, or one name: these events, also below the line.

    A name that has no room is left out, and a note counts it.

`at_least`
:   Leaves out the rare events.

    - A percent as a text: `at_least="5%"`. An event stays if at least 5% of one group had it.
    - A whole number: `at_least=10`. It stays if at least 10 patients of one group had it.

    One group is enough, so an event that is frequent only with the new drug is shown. If you leave
    it out, all events are shown. A note below the figure says what you chose.

`at_risk`
:   Who can have the event at all. The name of the event stands first, then the condition:
    `at_risk={"Prostate cancer": {"SEX": "M"}}`. The percent of this event is then out of the men,
    not out of all patients. The condition is a column of the patients, written as in `where=`. All
    other events stay out of everybody.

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
    labels={"AEDECOD": "Adverse event"},
)
```

### `compare=`: every event against one group

Each point is an adverse event. At the right are those that more patients had with the high dose.
The higher the point, the smaller is the p value. The dashed line stands at p = 0.05. With so many
tests a few small p values come by chance, so the figure shows what to look at. It is not a proof:

```python
began = {"TRTEMFL": "Y"}
safety.plot.volcano(adae, "AEDECOD", where=began, compare="Placebo")
```

### `column=`: another column

`AEBODSYS` is the class of each event, such as all events of the skin. A patient counts once in each
class:

```python
safety.plot.volcano(adae, column="AEBODSYS", where=began, compare="Placebo")
```

### Three groups

Each group is compared with placebo and gets its own color and symbol:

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

### `named=`: which events get a name

A number: the names of those with the smallest p values, above the line. If you write nothing it is
10:

```python
safety.plot.volcano(adae, "AEDECOD", where=began, compare="Placebo", named=4)
```

A list: these events, wherever they stand:

```python
safety.plot.volcano(
    adae,
    "AEDECOD",
    where=began,
    compare="Placebo",
    named=["Dizziness", "Nausea", "Diarrhoea"],
)
```

### `p_line=`: where the dashed line stands

The points above the line are full, the others are empty:

```python
safety.plot.volcano(adae, "AEDECOD", where=began, compare="Placebo", p_line=0.01)
```

`None` takes the line away:

```python
safety.plot.volcano(
    adae, "AEDECOD", where=began, compare="Placebo", p_line=None, named=3
)
```

### `measure=`: a ratio and not a difference

`"difference"` is one percent minus the other, and you get it if you write nothing. The risk ratio
is one percent divided by the other:

```python
safety.plot.volcano(
    adae, "AEDECOD", where=began, compare="Placebo", measure="risk ratio", named=5
)
```

The odds ratio takes the patients with the event divided by those without it:

```python
safety.plot.volcano(
    adae, "AEDECOD", where=began, compare="Placebo", measure="odds ratio", named=5
)
```

### `test=`: where the p value comes from

Fisher's exact test is right for rare events too, so you get it if you write nothing. The chi-square
test is the other one:

```python
safety.plot.volcano(
    adae, "AEDECOD", where=began, compare="Placebo", test="chi-square", named=5
)
```

### `at_least=`: only the more frequent events

With a percent:

```python
safety.plot.volcano(
    adae, "AEDECOD", where=began, compare="Placebo", at_least="5%", named=5
)
```

With a number of patients in one group:

```python
safety.plot.volcano(
    adae, "AEDECOD", where=began, compare="Placebo", at_least=3, named=5
)
```

### `at_risk=`: events that only some patients can have

Only men have a prostate. The percent of these events is then out of the men:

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

### `panels=`: a small figure for women and men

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

### When something is wrong

Without `compare=` there is no difference to show:

```{.python .error}
safety.plot.volcano(adae, "AEDECOD")
```

An event with a wrong name:

```{.python .error}
safety.plot.volcano(adae, "AEDECOD", compare="Placebo", named=["Diziness"])
```
