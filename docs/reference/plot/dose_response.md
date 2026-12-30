{{signature}}

## See also

| | |
|---|---|
| [`plot.means`](means.md) | Mean of each group over time |
| [`compare`](../compare.md) | Compare the groups: differences and ratios |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Relationship between two variables](../../guide/figures/two-numbers.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject. If a subject has several rows, select one with
    `where`, for example the row of one visit with `where={"AVISIT": "Week 24"}`.

`value`
:   Numeric column, for example `"CHG"`, the change from baseline. The figure shows its mean at each
    dose. Leave it out if you use `event`.

`dose`
:   Numeric column with the dose, drawn to scale. Its values are numbers such as `0.5`, not texts such as
    `"0.5 mg"`. Placebo is 0. Required.

`event`
:   Condition that defines a response, for example `event={"AVALC": "Y"}`, a column with yes or no, or
    `event={"CHG": "<=-4"}`, a decrease of at least 4. The figure then shows the percent with a
    response at each dose instead of a mean. The conditions are written as in `where`. Not available
    with `value`, `fit` or `subjects`.

`empty`
:   Meaning of an empty cell in the column of `event`. `"no"`: no response, and the subject stays in
    the denominator. Left out: unknown, and the subject is excluded.

    Use `"no"` for a column that is filled only for some subjects, such as the reason for
    discontinuation. Otherwise the percentages are far too high.

`fit`
:   Dose-response model, fitted to the individual values. Default: none, with straight lines between
    the means.

    - `"emax"`: Emax model. Requires at least 3 different doses.
    - `"sigmoid emax"`: Emax model with a slope parameter. Requires at least 4 different doses and
      more subjects.

    The figure also shows the ED50, the dose with half of the maximum effect. If the data do not
    determine the maximum, or if there are too few doses, no curve is drawn, and a note says why.

`subjects`
:   If `True`, also draws the individual values as small gray points.

`apart`
:   Condition for subjects without a place on the dose axis, such as an active control, for example
    `apart={"drug": "Metformin"}`. They are drawn at the right, behind a line, and are not part of
    the fit. Their dose may be empty.

`confidence`
:   Confidence level, between 0 and 1: `confidence=0.90` gives 90% intervals. It applies to the
    points and to the band of the curve. Means use the t distribution, percentages the Wilson
    method.

`legend_numbers`
:   Results of the fit in the legend. Requires `fit` and `by`. Without `by`, the ED50 is in the note.

    - `True`: all available results.
    - `"ed50"`: the dose with half of the maximum effect, with its interval.
    - `False`: names only.
    - A Python format, for example `"{ed50:.1f} ({low:.1f} to {high:.1f})"`.
    - A dictionary with your own headings. Each value is a name or a format.

## Examples

`teeth` has one row for each of 60 guinea pigs. They received one of three doses of vitamin C,
as orange juice or as ascorbic acid.

```python
import pandas as pd
import tabsummary as ts

teeth = pd.read_csv("data/teeth.csv")
names = {
    "dose": "Dose (mg a day)",
    "length": "Length of the tooth cells",
    "given_as": "Given as",
}
```

### The mean at each dose

The bars are 95% confidence intervals of the means. `value` is the second parameter, so its name
can be left out, as in the next examples.

```python
ts.plot.dose_response(teeth, value="length", dose="dose", labels=names)
```

### `by=`: one line for each group

```python
ts.plot.dose_response(teeth, "length", dose="dose", by="given_as", labels=names)
```

### `subjects=True`: show each subject

```python
ts.plot.dose_response(teeth, "length", dose="dose", subjects=True, labels=names)
```

### `event=` and `empty=`: a binary outcome

For percents, leave out `value` and define the event. Here, it is a stop of the treatment
because of an adverse event in a public CDISC study. The dose must be numeric, with 0 for
placebo. `DCSREAS` is the reason for stopping and is empty for subjects who completed the study.
`empty="no"` states that they did not have the event, so they are part of the denominator.

```python
adsl = pd.read_csv("data/adsl.csv")
adsl["dose"] = adsl["TRT01A"].map({"Placebo": 0, "Low Dose": 54, "High Dose": 81})
safety = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})
safety.plot.dose_response(
    dose="dose",
    event={"DCSREAS": "Adverse event"},
    empty="no",
    labels={"dose": "Dose (mg)"},
    y_axis={"label": "Discontinued due to an adverse event (%)"},
)
```

### `fit="emax"`: an Emax curve

A curve requires more doses. These are 210 simulated subjects with diabetes. They received
placebo, one of five doses of a new drug, or the established drug metformin.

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

The effect increases with the dose and approaches a maximum. The note states the ED50, the dose
with half of the maximum effect.

```python
ts.plot.dose_response(
    diabetes, "change", dose="dose", where=new_drug, fit="emax", labels=units
)
```

### `fit="sigmoid emax"`: a sigmoid Emax curve

This curve has an additional parameter for its steepness, so it can start flat and rise later.
It requires more doses and more subjects.

```python
ts.plot.dose_response(
    diabetes, "change", dose="dose", where=new_drug, fit="sigmoid emax", labels=units
)
```

### `x_axis=`: a log axis

The low doses are close together. On a log axis, they are spread out. Dose 0 cannot be shown on
a log axis, so it is placed at the left end, as a note states.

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

### `numbers_below=False`: remove the numbers

The row below the axis has the number of subjects at each dose. Other numbers are not available. A
dose with a single subject has a point without an interval.

```python
ts.plot.dose_response(teeth, "length", dose="dose", numbers_below=False, labels=names)
```

### `apart=`: separate an active control

The subjects on metformin have no dose of the new drug. They are separated by a line and not
used for the curve.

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

### `confidence=`: the confidence level

```python
ts.plot.dose_response(
    teeth, "length", dose="dose", by="given_as", confidence=0.8, labels=names
)
```

### `panels=`: one panel for each value

```python
ts.plot.dose_response(teeth, "length", dose="dose", panels="given_as", labels=names)
```

### `symbols=` and `line_types=`: the style of the groups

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

### `legend_numbers=`: statistics in the legend

`ed50` is the dose with half of the maximum effect. Look at its interval first: a lower
limit below 0, or a very wide interval, means that these doses do not determine the ED50: more low
doses would be needed. The format sets the number of digits:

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

### Errors

The names of the groups are not doses. First create a numeric column with the dose, as above:

```{.python .error}
ts.plot.dose_response(adsl, "AGE", dose="TRT01A")
```

A curve requires numeric values and is not available for percents:

```{.python .error}
safety.plot.dose_response(dose="dose", event={"DCSREAS": "Adverse event"}, fit="emax")
```
