# Laboratory values

Two figures that identify subjects with abnormal laboratory values.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)
```

## Shift plot: baseline against a later value

Each point is one subject. Points above the diagonal line are subjects whose value increased. The legend
gives the number of subjects who were not high at baseline and became high.

```python
safety.plot.shift(
    adlb,
    "AVAL",
    baseline={"AVISIT": "Baseline"},
    where={"PARAMCD": "ALT"},
    uln="ANRHI",
    labels={"AVAL": "ALT (U/L)"},
).x_axis(scale="log")
```

Both axes are the same, so `.x_axis(scale="log")` changes both.

`uln` names the variable with the upper limit of normal, here `ANRHI`. This limit differs between men and
women. A single number also works. `per_subject="lowest"` or `per_subject="last"` selects another value after
baseline. `"last"` also needs `time`.

## Hy's law plot: potential liver injury

Each point is one subject: the highest ALT on the horizontal axis and the highest bilirubin on the
vertical axis, both as multiples of the upper limit of normal. Subjects in the upper right area may have
severe drug-induced liver injury and need a clinical review. Their names stand beside the points.
In this study, no subject is in this area.

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    parameter="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    uln="ANRHI",
    time="ADY",
    where={"PARAMCD": ["ALT", "BILI"], "AVISITN": ">1"},
)
```

With `time`, both values must be elevated within 30 days. `within_days` changes this period.

## Parameters

All parameters: [`ts.plot.shift`](../../reference/plot/shift.md), [`ts.plot.hys_law`](../../reference/plot/hys_law.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
