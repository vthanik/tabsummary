{{signature}}

## See also

| | |
|---|---|
| [`plot.means`](means.md) | The mean of each group over time |
| [`compare`](../compare.md) | Each dose against placebo, as a table |
| [Words of all figures](index.md#words-of-all-figures) | Colors, axes, legend and size |
| [Two numbers against each other](../../guide/figures/two-numbers.md) | The guide to it |

## Parameters

`data`
:   Your table, from pandas or Polars, with one row for each person. If a person has several rows,
    choose one with `where={"AVISIT": "Week 24"}`.

`value`
:   The column with the numbers, for example `"CHG"`. The figure shows the mean at each dose. Leave
    it out if you use `event=`.

`dose`
:   The column with the dose. You always need it. It must hold numbers, so `0.5` and not `"0.5 mg"`,
    and none below 0. Placebo is 0. The distances on the axis are true: a dose of 10 stands ten
    times as far from 0 as a dose of 1.

`event`
:   Shows a percent at each dose and not a mean. Write who counts as a yes, first the column and
    then the value: `event={"AVALC": "Y"}`. The conditions are those of
    [`where=`](../summary.md#parameters), so `{"CHG": "<=-4"}` also works.

    An empty cell means "not known", and this person is left out. If it means "no" in your data, add
    `empty="no"`. `event=` does not go together with `value`, `fit=` or `subjects=`.

`empty`
:   What an empty cell in the column of `event=` means. `"no"`: it did not happen, and the person
    counts in the 100%. If you leave it out, nobody knows, and the person does not count.

    An example: a column has the reason why a patient stopped, and it is empty for all who did not
    stop. Then write `empty="no"`. Without it the percents are far too high.

`fit`
:   Draws a curve through the doses. It is calculated from every single value and not from the
    means.

    - `"emax"`: the effect grows with the dose and then levels off. It needs 3 different doses or
      more.
    - `"sigmoid emax"`: the curve can also start flat and then rise fast, like an S. It needs 4
      different doses or more, and more people.

    The figure then also gives the ED50, the dose with half of the largest effect: in a note, or in
    the legend if there are groups. If the data do not show where the effect levels off, there is no
    curve, and a note says why. If you leave it out, there is a point for each dose, with straight
    lines between them.

`subjects`
:   `True` also draws the value of each person, small and grey. `False` shows only the means.

`apart`
:   People who stand at the right behind a line, because their drug has no place on the dose axis.
    Usually they got another drug to compare with. Write the column first and then the value:
    `apart={"drug": "Metformin"}`. They are not part of the curve, and their dose may be empty.

`confidence`
:   How sure the intervals are, as a number between 0 and 1. It counts for the lines at the points
    and for the band of the curve. `0.90` gives shorter ones. For means it is the interval of the t
    distribution, for percents that of Wilson.

`legend_numbers`
:   What stands beside the names in the legend.

    - `True`: everything that is known. This is what you get.
    - A word, or a list in your order: `legend_numbers="ed50"`. The word is `"ed50"`, the dose with
      half of the effect, with its interval. The curve has it only with `fit=`.
    - A text with your digits: `"{ed50:.1f} ({low:.1f} to {high:.1f})"`.
    - A dictionary with your own headings. The value is a word or such a text.
    - `False`: only the names.

    It needs `fit=`.

## Examples

`teeth` has one row for each of 60 guinea pigs. They got vitamin C in one of three doses, as orange
juice or as pure vitamin.

```python
import pandas as pd
import tabular_summary as ts

teeth = pd.read_csv("data/teeth.csv")
names = {
    "dose": "Dose (mg a day)",
    "length": "Length of the tooth cells",
    "given_as": "Given as",
}
```

### The mean at each dose

The bars are 95% intervals: they show how exact each mean is. You can leave out `value=`, as the
next examples do.

```python
ts.plot.dose_response(teeth, value="length", dose="dose", labels=names)
```

### `by=`: one line for each group

```python
ts.plot.dose_response(teeth, "length", dose="dose", by="given_as", labels=names)
```

### `subjects=True`: every single value

```python
ts.plot.dose_response(teeth, "length", dose="dose", subjects=True, labels=names)
```

### `event=` and `empty=`: percents and not means

Leave the column with the numbers out, and say who counts. Here: how many patients of a public CDISC
study stopped because of an adverse event? The dose must be a number, and placebo is 0. `DCSREAS` is
the reason for stopping. It is empty for patients who completed the study. `empty="no"` says that
they had no such event, so they count too.

```python
adsl = pd.read_csv("data/adsl.csv")
adsl["dose"] = adsl["TRT01A"].map({"Placebo": 0, "Low Dose": 54, "High Dose": 81})
safety = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})
safety.plot.dose_response(
    dose="dose",
    event={"DCSREAS": "Adverse event"},
    empty="no",
    labels={"dose": "Dose (mg)"},
    y_axis={"label": "Stopped because of an adverse event (%)"},
)
```

### `fit="emax"`: a curve that levels off

A curve needs more doses. These 210 patients with diabetes are made up. They got placebo, one of
five doses of a new drug, or the known drug metformin.

```python
import numpy as np

chance = np.random.default_rng(7)
dose = np.repeat([0, 1, 3, 10, 30, 100, 0], 30)
drug = np.repeat(["New drug", "Metformin"], [180, 30])
effect = np.where(drug == "Metformin", 1.0, 1.4 * dose / (dose + 8))
diabetes = pd.DataFrame({
    "drug": drug,
    "dose": dose,
    "change": (-0.1 - effect + chance.normal(0, 0.7, 210)).round(1),
})
units = {"dose": "Dose (mg)", "change": "Change of HbA1c (%)"}
new_drug = {"drug": "New drug"}
```

The effect grows with the dose, but less and less. The note says at which dose half of the largest
effect is reached (ED50).

```python
ts.plot.dose_response(
    diabetes, "change", dose="dose", where=new_drug, fit="emax", labels=units
)
```

### `fit="sigmoid emax"`: with a free steepness

This curve can also start flat and rise late. It has one more number to find, so it needs more doses
and more patients.

```python
ts.plot.dose_response(
    diabetes, "change", dose="dose", where=new_drug, fit="sigmoid emax", labels=units
)
```

### `x_axis=`: a log axis

The low doses stand close together. A log axis gives them the same room. Dose 0 has no place on a
log axis, so it stands at the left end, and a note says so.

```python
ts.plot.dose_response(
    diabetes,
    "change",
    dose="dose",
    where=new_drug,
    fit="emax",
    x_axis={"scale": "log"},
    labels=units,
)
```

### `apart=`: another drug at the right

The patients on metformin have no dose of the new drug. They stand behind a line, and the curve does
not use them.

```python
ts.plot.dose_response(
    diabetes,
    "change",
    dose="dose",
    apart={"drug": "Metformin"},
    fit="emax",
    labels=units,
)
```

### `confidence=`: another interval

```python
ts.plot.dose_response(
    teeth, "length", dose="dose", by="given_as", confidence=0.8, labels=names
)
```

### `panels=`: a small figure for each value

```python
ts.plot.dose_response(teeth, "length", dose="dose", panels="given_as", labels=names)
```

### `symbols=` and `line_types=`: the look of each group

```python
ts.plot.dose_response(
    teeth,
    "length",
    dose="dose",
    by="given_as",
    symbols={"Orange juice": "square", "Vitamin C": "triangle"},
    line_types={"Orange juice": "solid", "Vitamin C": "dotted"},
    labels=names,
)
```

### `legend_numbers=`: what stands beside the names

`ed50` is the dose with half of the effect of the curve. You choose the digits:

```python
ts.plot.dose_response(
    teeth,
    "length",
    dose="dose",
    by="given_as",
    fit="emax",
    legend_numbers={"Half of the effect at": "{ed50:.2f} mg ({low:.2f} to {high:.2f})"},
    labels=names,
)
```

### When something is wrong

The name of a group is not a dose. Make a column with the dose as a number first, as above:

```{.python .error}
ts.plot.dose_response(adsl, "AGE", dose="TRT01A")
```

A curve needs the numbers themselves. It is not made for percents:

```{.python .error}
safety.plot.dose_response(dose="dose", event={"DCSREAS": "Adverse event"}, fit="emax")
```
