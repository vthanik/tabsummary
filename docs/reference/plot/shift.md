{{signature}}

## See also

| | |
|---|---|
| [`plot.hys_law`](hys_law.md) | Two laboratory values of the same patient, for liver injury |
| [`plot.scatter`](scatter.md) | Any two columns against each other |
| [`crosstab`](../crosstab.md) | The same question as a table: low, normal and high, before and after |
| [Laboratory values](../../guide/figures/laboratory.md) | The guide to it |

## Parameters

`data`
:   The table with the values, from pandas or Polars. It has one row for each patient, test and
    visit. Choose one test with `where={"PARAMCD": "ALT"}`, or give each test its own figure with
    `panels=`.

`value`
:   The column with the measured values, `value="AVAL"`. It must hold numbers. Its label becomes the
    text of both axes, so write a name with the unit in `labels=`: `labels={"AVAL": "ALT (U/L)"}`.

`start`
:   Where the first value of each patient stands. You always need it.

    - A dictionary says which rows hold it: `start={"AVISIT": "Baseline"}` or
      `start={"ABLFL": "Y"}`. All other rows are later values.
    - A name says which column holds it: `start="BASE"`. Then every row counts as a later value,
      also the row of the baseline visit. Leave that row out with `where=`.

    `BASE` and the value at the visit "Baseline" can differ for some patients: in the ALT data below
    they do for 20 of 252, so look in the plan of the study which one to use.

    Each patient must have one first value only. Two different ones stop the figure with a message.
    Patients without a first or a later value are not shown, and a note counts them.

`take`
:   Which of the later values is shown.

    - `"highest"`: for values that are bad when they are high, such as ALT.
    - `"lowest"`: for values that are bad when they are low, such as calcium or hemoglobin.
    - `"last"`: the value at the end. It needs `time=`.

`time`
:   The column with the day or the number of the visit, `time="ADY"`. It must hold numbers.

    - With `take="last"` you need it, because the figure must know which visit came last.
    - With `"highest"` and `"lowest"` you may leave it out. If you write it, and `start=` is a
      dictionary, only values from after the start count. Values of an earlier visit are then left
      out.

`low`
:   The lower limit of normal.

    - A number: `low=2.1`, the same for everybody.
    - A column: `low="ANRLO"`. Each patient is judged by the own limit.

    A dashed line shows the limit. The legend gets a column "Became low": how many were below the
    limit later, of all who were not below it at the start. It is mostly used with `take="lowest"`.

`high`
:   The upper limit of normal, written like `low=`: a number, `high=21`, or a column,
    `high="ANRHI"`.

    The legend gets a column "Became high". If the limits differ between patients, for example
    between women and men, a band goes from the smallest to the largest limit. The count still uses
    the own limit of each patient. You can use `low=` and `high=` together.

`multiples`
:   `True` divides both values of a patient by the upper limit of this patient. `2` then means "two
    times the upper limit". It needs `high=`.

    Use it if the limits differ much, or if several tests with other units stand in one figure with
    `panels=`. If you leave it out, the axes show the values as they are.

`legend_numbers`
:   What stands beside the names in the legend.

    - `True`: everything that is known. This is what you get.
    - A word, or a list in your order: `legend_numbers=["n", "high"]`. The words are `"n"` (how many
      patients), `"high"` (how many became high) and `"low"` (how many became low).
    - A text with your digits: `"{high} of {high_of}"`.
    - A dictionary with your own headings. The value is a word or such a text.
    - `False`: only the names.

    `"high"` needs `high=`, and `"low"` needs `low=`.

## Examples

The data are from a public CDISC study: `adsl` has one row for each patient. `adlb` has one row for
each patient, laboratory test and visit. ALT is a liver value, and "Baseline" is the visit before
the first dose. `ANRHI` is the upper limit of normal.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
alt = {"PARAMCD": "ALT"}
```

### One point for each patient

Across stands the ALT at baseline, and up stands the highest ALT after it. A point above the slanted
line went up.

```python
ts.plot.shift(
    adlb,
    value="AVAL",
    id="USUBJID",
    where=alt,
    start={"AVISIT": "Baseline"},
    labels={"AVAL": "ALT (U/L)"},
)
```

### The groups of a study

`ts.subject_data` knows the patients and their treatment. The figure then needs no `id=` and no
`by=`:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"TRT01A": "Treatment", "AVAL": "ALT (U/L)"},
)
safety.plot.shift(adlb, "AVAL", where=alt, start={"AVISIT": "Baseline"})
```

### `start=`: the rows or the column with the first value

`{"AVISIT": "Baseline"}` above says which rows hold the first value. If each row has it in a column,
name the column. Then leave out the rows of the baseline visit, because every row counts as a later
value:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": "ALT", "AVISITN": ">1"},
    start="BASE",
)
```

### `high=`: the upper limit of normal

One number for everybody. The legend counts who became high:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": "BILI"},
    start={"AVISIT": "Baseline"},
    high=21,
    labels={"AVAL": "Bilirubin (umol/L)"},
)
```

A column, if the limit differs between patients. Each patient is judged by the own limit, and the
band shows all of them. The log axis gives the small values more room:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    high="ANRHI",
    y_axis="log",
)
```

### `low=`: the lower limit of normal

Calcium can be too low. Then look at the lowest value after baseline, with `take="lowest"`:

```python
calcium = {"AVAL": "Calcium (mmol/L)"}
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": "CA"},
    start={"AVISIT": "Baseline"},
    take="lowest",
    low=2.1,
    labels=calcium,
)
```

`low=` and `high=` together:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": "CA"},
    start={"AVISIT": "Baseline"},
    take="lowest",
    low=2.1,
    high="ANRHI",
    labels=calcium,
)
```

### `take=`, `time=`: the highest, the lowest or the last value

`"highest"` is used if you say nothing. `"last"` takes the last visit of each patient, and needs the
column with the day or the number of the visit in `time=`:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    take="last",
    time="ADY",
    high="ANRHI",
)
```

### `multiples=`: times the upper limit

Both values are divided by the upper limit of the patient. So `1` is the limit for everybody:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    high="ANRHI",
    multiples=True,
)
```

### `panels=`: a small figure for each test

Tests with other units fit on the same axes if you use `multiples=True`:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": ["ALT", "BILI"]},
    start={"AVISIT": "Baseline"},
    high="ANRHI",
    multiples=True,
    panels="PARAMCD",
    levels={"PARAMCD": {"ALT": "ALT", "Bilirubin": "BILI"}},
    labels={"AVAL": "Value"},
)
```

Or a small figure for each visit:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": "ALT", "AVISITN": ">1"},
    start="BASE",
    high="ANRHI",
    panels="AVISIT",
)
```

### `marks=`: show some patients

A symbol stands on the point of each patient for whom the condition is true. Here it shows whose
bilirubin was high too, and `"data"` names the table that holds it:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    high="ANRHI",
    marks={
        "Bilirubin high after baseline": {
            "data": adlb,
            "where": {"PARAMCD": "BILI", "ANRIND": "HIGH", "AVISITN": ">1"},
            "symbol": "square",
            "color": "black",
            "fill": False,
        }
    },
)
```

### `x_axis=`, `y_axis=`, `colors=`, `symbols=`

Both axes always have the same range, so what you say about one axis is used for the other too. A
value beyond the end of an axis stands as a triangle at the edge:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    x_axis={"label": "ALT before the first dose (U/L)", "min": 0, "max": 100},
    y_axis={"label": "Highest ALT under treatment (U/L)", "ticks": "every 20"},
    colors={"Placebo": "#7a7a7a", "Low Dose": "#e08a00", "High Dose": "#a3123a"},
    symbols={"Placebo": "circle", "Low Dose": "triangle", "High Dose": "diamond"},
)
```

[All words that figures share](index.md#words-of-all-figures)

### The numbers behind the points

`.numbers` has one row for each point:

```python
figure = safety.plot.shift(
    adlb, "AVAL", where=alt, start={"AVISIT": "Baseline"}, high="ANRHI"
)
figure.numbers.head(4)
```

### `legend_numbers=`: what stands beside the names

`"n"` is the number of patients. `"high"` is how many went from normal to high, `"low"` from normal
to low:

```python
safety.plot.shift(
    adlb,
    "AVAL",
    where=alt,
    start={"AVISIT": "Baseline"},
    high="ANRHI",
    legend_numbers={"n": "n", "Normal to high": "{high} of {high_of}"},
)
```

### When something is wrong

`take="last"` cannot know which visit is the last one without `time=`:

```{.python .error}
safety.plot.shift(adlb, "AVAL", where=alt, start={"AVISIT": "Baseline"}, take="last")
```

Two tests at once give two first values for one patient:

```{.python .error}
safety.plot.shift(
    adlb,
    "AVAL",
    where={"PARAMCD": ["ALT", "BILI"]},
    start={"AVISIT": "Baseline"},
)
```
