# One patient

For the story of one patient, for example in a safety report. `subject=` names the patient. A list of
ids makes one page for each.

```python
import pandas as pd
import tabular_summary as ts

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

## Everything that lasted some time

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

An arrow says that no end is recorded. `bars=` can hold several parts, for example adverse events and
medicines, each with its own table.

## Values and events on the same days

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
            "data": adae.drop_duplicates(["USUBJID", "AEDECOD", "ASTDY"]),
            "start": "ASTDY",
            "end": "AENDY",
            "text": "AEDECOD",
        },
    },
)
```

Each part of `panels=` names its columns. `"value"` and `"day"` give a line, `"start"` and `"end"`
give bars, and `"day"` alone gives symbols.

## Parameters

Every parameter with its default: [`ts.plot.timeline`](../../reference/plot/timeline.md), [`ts.plot.profile`](../../reference/plot/profile.md). Colors, axes and lines are the same in
all figures: [Figures](../figures.md#change-anything).
