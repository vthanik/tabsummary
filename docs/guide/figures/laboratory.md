# Laboratory values

Two figures that identify patients with abnormal laboratory values.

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

Each point is one patient. Points above the diagonal line are patients whose value increased. The legend
gives the number of patients who were not high at baseline and became high.

```python
safety.plot.shift(
    adlb,
    "AVAL",
    start={"AVISIT": "Baseline"},
    where={"PARAMCD": "ALT"},
    high="ANRHI",
    x_axis={"label": "Baseline ALT (U/L)", "scale": "log", "min": 5, "max": 200},
    y_axis={"label": "Highest ALT after baseline (U/L)", "scale": "log", "min": 5, "max": 200},
)
```

`high` names the column with the upper limit of normal, here `ANRHI`. This limit differs between men and
women. A single number also works. `take="lowest"` or `take="last"` selects another value after
baseline. `"last"` also needs `time`.

## Hy's law plot: potential liver injury

Each point is one patient: the highest ALT on the horizontal axis and the highest bilirubin on the
vertical axis, both as multiples of the upper limit of normal. Patients in the upper right area may have
severe drug-induced liver injury and need a clinical review.

```python
safety.plot.hys_law(
    adlb,
    "AVAL",
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    time="ADY",
    where={"PARAMCD": ["ALT", "BILI"], "AVISITN": ">1"},
)
```

With `time`, both values must be elevated within 30 days. `within_days` changes this period.

## Parameters

All parameters: [`ts.plot.shift`](../../reference/plot/shift.md), [`ts.plot.hys_law`](../../reference/plot/hys_law.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
