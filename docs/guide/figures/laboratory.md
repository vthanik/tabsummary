# Laboratory values

Two figures that show single patients with a value that needs a look.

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
    labels={"TRT01A": "Treatment"},
)
```

## Shift: the start against a later value

One point for each patient. Points above the slanted line went up. The legend counts the patients
who became high.

```python
safety.plot.shift(
    adlb,
    "AVAL",
    start={"AVISIT": "Baseline"},
    where={"PARAMCD": "ALT"},
    high="ANRHI",
    x_axis={"label": "ALT at the start (U/L)", "scale": "log", "min": 5, "max": 200},
    y_axis={"label": "Highest ALT later (U/L)", "scale": "log", "min": 5, "max": 200},
)
```

`high="ANRHI"` names the column with the upper limit, because it differs between men and women. One
number works too. `take="lowest"` or `take="last"` chooses another later value. "Last" also needs `time=`.

## Liver values: Hy's law

One point for each patient: the highest ALT across, the highest bilirubin up, both as multiples of
the upper limit of normal. A patient in the upper right part may have a severe liver injury.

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

With `time=`, both values must be high within 30 days. `within_days=` changes that.

## Parameters

Every parameter with its default: [`ts.plot.shift`](../../reference/plot/shift.md), [`ts.plot.hys_law`](../../reference/plot/hys_law.md). Colors, axes and lines are the same in
all figures: [Figures](../figures.md#change-anything).
