# Flow, sets and gaps

Where people go during a study, what they have in common, and which values are missing.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adlb = pd.read_csv("data/adlb.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)
```

## Flow of the patients

The figure that CONSORT asks for in the report of a randomized trial. It takes the table with one
row for each patient. The data hold only randomized patients, so the others are written as counts:

```python
ts.plot.flow(
    adsl,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
    assessed=306,
    excluded={"Did not pass the screening": 52},
    received={"SAFFL": "Y"},
    stopped="DCSREAS",
    analyzed={"SAFFL": "Y"},
)
```

`stopped="DCSREAS"` names the column with the reasons. It is empty for patients who did not stop. The
counts must add up: if they do not, an error says where they differ.

## From one category to the next

Each bar is a category at a visit, and each band shows the patients who go on to the next one:

```python
safety.plot.sankey(
    adlb,
    "ANRIND",
    time="AVISIT",
    where={"PARAMCD": "CREAT"},
    levels={"ANRIND": {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}},
)
```

Who has no value at a visit is shown as "Missing", so every visit has the same total.

## A whole and its parts

The inner ring is the class of the adverse event, and the outer ring is the term. Here every row counts,
so these are events and not patients:

```python
ts.plot.sunburst(
    adae,
    ["AEBODSYS", "AEDECOD"],
    where={"TRTEMFL": "Y"},
    unit="events",
    smallest=0.02,
)
```

Parts below 2% of the whole are joined to "Other". Without `smallest=` the border is 1%, and
`smallest=0` shows all. `by=` makes one page for each group.

## Two or three sets

Who had both adverse events? Each patient counts once, in the part where he or she belongs:

```python
safety.plot.venn(
    adae,
    {
        "Itching": {"AEDECOD": ["Pruritus", "Application site pruritus"]},
        "Redness": {"AEDECOD": ["Erythema", "Application site erythema"]},
    },
    where={"TRTEMFL": "Y"},
)
```

## Four sets or more

Each column is one combination, with a dot for each adverse event in it:

```python
safety.plot.upset(
    adae,
    {
        "Itching": {"AEDECOD": ["Pruritus", "Application site pruritus"]},
        "Redness": {"AEDECOD": ["Erythema", "Application site erythema"]},
        "Rash": {"AEDECOD": "Rash"},
        "Dizziness": {"AEDECOD": "Dizziness"},
        "Nausea": {"AEDECOD": "Nausea"},
    },
    where={"TRTEMFL": "Y"},
    most=12,
)
```

## Which values are missing?

Each row is a pattern. It shows at which visits the patients have a value, and how many patients share
this pattern:

```python
safety.plot.missing(
    advs,
    "AVAL",
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    labels={"AVISIT": "Visit", "AVAL": "Systolic blood pressure"},
)
```

Without `time=` the columns of one table stand beside each other: `ts.plot.missing(liver)`.

## Parameters

Every parameter with its default: [`ts.plot.flow`](../../reference/plot/flow.md), [`ts.plot.sankey`](../../reference/plot/sankey.md), [`ts.plot.sunburst`](../../reference/plot/sunburst.md), [`ts.plot.venn`](../../reference/plot/venn.md), [`ts.plot.upset`](../../reference/plot/upset.md), [`ts.plot.missing`](../../reference/plot/missing.md). Colors, axes and lines are the same in
all figures: [Figures](../figures.md#change-anything).
