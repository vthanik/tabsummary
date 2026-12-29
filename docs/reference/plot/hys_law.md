{{signature}}

## See also

| | |
|---|---|
| [`plot.shift`](shift.md) | One laboratory value before and after the start |
| [`plot.profile`](profile.md) | All values and events of one patient, day by day |
| [`counts`](../counts.md) | A table that counts patients with high values |
| [Laboratory values](../../guide/figures/laboratory.md) | The guide to it |

## Parameters

`data`
:   The table with the values, from pandas or Polars. It has one row for each patient, test and
    visit, so ALT and bilirubin stand below each other and not side by side. It may hold other tests
    too. Leave out the visits before treatment with `where=`, for example `where={"AVISITN": ">1"}`.

`value`
:   The column with the measured values, `value="AVAL"`. The figure takes the highest one of each
    patient.

`test`
:   The column that names the test, `test="PARAMCD"`. The names in `liver=` and `bilirubin=` are
    looked up in this column.

`liver`
:   Which test is the liver value. Write the name as it stands in the column of `test=`.

    - One test: `liver="ALT"`.
    - Several tests: `liver=["ALT", "AST"]`. The highest value of all of them counts. This is the
      usual way for a report, because the rule says "ALT or AST".

`bilirubin`
:   The name of total bilirubin in the column of `test=`, `bilirubin="BILI"`. Direct bilirubin is
    another test and does not belong here.

`upper`
:   The upper limit of normal. All values are divided by it, so `3` means "three times the upper
    limit".

    - A column: `upper="ANRHI"`. Each row is divided by its own limit.
    - `upper=1`, if your values are divided already.

`time`
:   The column with the day, `time="ADY"`. It must hold numbers.

    With it, the high liver value and the high bilirubin must lie close together. How close, says
    `within_days=`. A patient with both, but too far apart, gets a cross and is counted in brackets,
    such as "(+1)".

    If you leave it out, both may be high at any time.

`within_days`
:   The largest number of days between a high liver value and a high bilirubin. It works only
    together with `time=`. A note below the figure says the number.

`limits`
:   From where on a value is high, as two multiples of the upper limit: `limits=(3, 2)`.

    - The first number is for the liver value. A value that is **equal** to it is high already.
    - The second number is for bilirubin. A value must be **above** it.

    These are the usual borders of Hy's law. Lower ones, such as `(1.5, 1)`, show patients who come
    near.

`legend_numbers`
:   What stands beside the names in the legend.

    - `True`: everything that is known. This is what you get.
    - A word, or a list in your order: `legend_numbers=["n", "possible"]`. The words are `"n"` (how
      many patients) and `"possible"` (how many are in the upper right part).
    - A text with your digits: `"{possible}/{n}"`.
    - A dictionary with your own headings. The value is a word or such a text.
    - `False`: only the names.

## Examples

The data are from a public CDISC study: `adsl` has one row for each patient, `adlb` one row for each
patient, laboratory test and visit. ALT and AST are liver values, and `ANRHI` is the upper limit of
normal.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"TRT01A": "Treatment"},
)
after = {"AVISITN": ">1"}
```

### `test=`, `bilirubin=`: which test is which

Say which column names the test (`test=`), which test is the liver value (`liver=`), which one is
total bilirubin (`bilirubin=`), and where the upper limit stands (`upper=`). `where=` leaves out the
visit before treatment.

```python
safety.plot.hys_law(
    adlb,
    value="AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
)
```

### Any table, without `ts.subject_data`

This small made-up table has four patients. Patients 1 and 2 are in the upper right part and need a
closer look:

```python
labs = pd.DataFrame({
    "patient": [1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4],
    "test": ["ALT", "AST", "BILI"] * 4,
    "day": [29, 29, 36, 29, 29, 120, 15, 15, 15, 57, 57, 57],
    "value": [210, 150, 52, 190, 100, 48, 40, 150, 14, 25, 22, 11],
    "limit": [40, 35, 21] * 4,
})
ts.plot.hys_law(
    labs,
    "value",
    id="patient",
    test="test",
    liver="ALT",
    bilirubin="BILI",
    upper="limit",
)
```

### `liver=`: ALT, AST or both

With a list, the higher one of the two counts. Patient 3 has a normal ALT, but a high AST, and moves
to the right:

```python
ts.plot.hys_law(
    labs,
    "value",
    id="patient",
    test="test",
    liver=["ALT", "AST"],
    bilirubin="BILI",
    upper="limit",
)
```

### `time=`: both high at about the same time

Name the column with the day. Both values must then be high within 30 days. Patient 2 had the high
bilirubin three months after the high ALT, and gets a cross:

```python
ts.plot.hys_law(
    labs,
    "value",
    id="patient",
    test="test",
    liver="ALT",
    bilirubin="BILI",
    upper="limit",
    time="day",
)
```

### `within_days=`: another number of days

With 100 days, both patients count:

```python
ts.plot.hys_law(
    labs,
    "value",
    id="patient",
    test="test",
    liver="ALT",
    bilirubin="BILI",
    upper="limit",
    time="day",
    within_days=100,
)
```

### `upper=`: a column, or values that are divided already

If your column holds multiples of the upper limit, write `upper=1`:

```python
labs["times"] = labs["value"] / labs["limit"]
ts.plot.hys_law(
    labs,
    "times",
    id="patient",
    test="test",
    liver="ALT",
    bilirubin="BILI",
    upper=1,
)
```

### `limits=`: other borders

The first number is for the liver test, the second one for bilirubin. Without it they are 3 and 2.
Lower borders find patients earlier:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    time="ADY",
    where=after,
    limits=(1.5, 1),
)
```

### `panels=`: a small figure for each value of a column

The numbers in the corners then have no text, and a note explains them:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
    panels="SEX",
    levels={"SEX": {"Women": "F", "Men": "M"}},
)
```

### `marks=`: show some patients

A symbol stands on the point of each patient for whom the condition is true. Here it shows whose ALT
was high before the first dose already:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
    marks={
        "ALT high at baseline": {
            "data": adlb,
            "where": {"PARAMCD": "ALT", "ANRIND": "HIGH", "AVISITN": 1},
            "symbol": "square",
            "color": "black",
            "fill": False,
        }
    },
)
```

### `x_axis=`, `y_axis=`, `colors=`

Both axes are log axes: each step multiplies the value. `"linear"` gives normal axes:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
    x_axis={"scale": "linear", "ticks": "every 1", "min": 0, "max": 5},
    y_axis={"scale": "linear", "ticks": "every 1", "min": 0, "max": 3},
    colors={"Placebo": "#7a7a7a", "Low Dose": "#e08a00", "High Dose": "#a3123a"},
)
```

[All words that figures share](index.md#words-of-all-figures)

### Who is in the upper right part?

`.numbers` has one row for each patient. `possible` is true for those who need a closer look:

```python
figure = ts.plot.hys_law(
    labs,
    "value",
    id="patient",
    test="test",
    liver=["ALT", "AST"],
    bilirubin="BILI",
    upper="limit",
    time="day",
)
figure.numbers[["subject", "liver", "bilirubin", "possible"]]
```

### `legend_numbers=`: what stands beside the names

`"n"` is the number of patients, `"possible"` how many are in the upper right part:

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
    legend_numbers=["n", "possible"],
)
```

### When something is wrong

The figure cannot guess the names of the tests:

```{.python .error}
safety.plot.hys_law(adlb, "AVAL", where=after)
```

A name that the column does not hold stops the figure:

```{.python .error}
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="TBL",
    upper="ANRHI",
    where=after,
)
```

A test cannot be the liver value and the bilirubin at once:

```{.python .error}
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver=["ALT", "BILI"],
    bilirubin="BILI",
    upper="ANRHI",
    where=after,
)
```
