# Individual patients

These figures show the course of a single patient, for example for a safety narrative. `subject` selects
the patient. A list of ids creates one page per patient.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)
```

## Timeline of events

```python
safety.plot.timeline(
    subject="01-718-1427",
    bars={
        "Adverse events": {
            "data": adae.drop_duplicates(["USUBJID", "AEDECOD", "ASTDY"]),
            "start": "ASTDY",
            "end": "AENDY",
            "text": "AEDECOD",
            "color": "AESEV",
        }
    },
    colors={"MILD": "#cfe0f3", "MODERATE": "#f2a25c", "SEVERE": "#c8553d"},
)
```

An arrow means that no end date is recorded. `bars` can have several sections, for example adverse events
and medications, each with its own data set.

## Patient profile: values and events

```python
safety.plot.profile(
    subject="01-714-1195",
    panels={
        "ALT (U/L)": {
            "data": adlb,
            "where": {"PARAMCD": "ALT"},
            "value": "AVAL",
            "day": "ADY",
            "high": "ANRHI",
        },
        "Bilirubin (umol/L)": {
            "data": adlb,
            "where": {"PARAMCD": "BILI"},
            "value": "AVAL",
            "day": "ADY",
            "high": "ANRHI",
        },
        "Adverse events": {
            "data": adae,
            "start": "ASTDY",
            "end": "AENDY",
            "text": "AEDECOD",
        },
    },
)
```

Each entry of `panels` names its columns. `"value"` and `"day"` draw a line, `"start"` and `"end"` draw
bars, and `"day"` alone draws symbols. `"high"` is the upper limit of the normal range, which is shaded.
Values above it are triangles.

To change a panel, call the method of the part and name the panel, for example
`.y_axis(panel="ALT (U/L)", limits=(0, 60))`. More panels, such as doses or the response to treatment, are
on [the page of the figure](../../reference/plot/profile.md).

## Parameters

All parameters: [`ts.plot.timeline`](../../reference/plot/timeline.md), [`ts.plot.profile`](../../reference/plot/profile.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
