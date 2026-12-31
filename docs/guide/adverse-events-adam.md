---
description: Make the adverse event tables of a clinical study report in Python from the ADaM datasets ADSL and ADAE, by system organ class and preferred term, with each patient counted once.
---

# Adverse event tables from ADaM

An adverse event table counts patients, not events: a patient with three headaches is one patient with a
headache. The percentages refer to all treated patients, also those without any event. This page makes the
usual tables from ADSL (one row for each patient) and ADAE (one row for each event).

## Say who is in the table

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")

safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
```

`safety` holds the safety population and its treatments. Every table that you make from it has the same columns
and the same N. If your data are SAS files, [read them with their labels](subjects.md).

## The overview

Each row is a condition on ADAE. `{}` stands for any event:

```python
safety.counts(
    adae,
    where={"TRTEMFL": "Y"},
    flags={
        "Any adverse event": {},
        "Related to study drug": {"AEREL": ["PROBABLE", "POSSIBLE", None]},
        "Severe": {"AESEV": "SEVERE"},
        "Serious": {"AESER": "Y"},
        "Fatal": {"AEOUT": "FATAL"},
    },
)
```

`None` counts events with an empty relationship as related. Your analysis plan says whether that is right for
your study.

## System organ class and preferred term

```python
terms = safety.counts(
    adae,
    {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    where={"TRTEMFL": "Y"},
    top_rows={"Any adverse event": "any"},
    at_least="10%",
)
terms
```

The most frequent class and term come first. `at_least="10%"` keeps the terms that 10% or more of the patients
have in at least one treatment. The counts of a class still include the terms that are not shown.

## The most severe event of each patient

```python
safety.counts(
    adae,
    {"AEDECOD": "Preferred term", "AESEV": "Severity"},
    where={"TRTEMFL": "Y"},
    highest="AESEV",
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    at_least="10%",
)
```

A patient with a mild and a severe rash counts once, as severe. List the levels from the lowest to the
highest.

## Check a number

Which patients are behind a cell?

```python
terms.rows_behind("Application site pruritus", "High Dose")
```

## Save it

```{.python .skip}
import tabreport as tr

report = tr.Report(terms).title(
    "Table 14.3.1.2",
    "Adverse events in at least 10% of patients in any treatment",
    "Safety population",
)
report.save("ae-terms.pdf", "ae-terms.docx", "ae-terms.rtf")
```

## Next steps

- [Count events](events.md): events and patients side by side, rates by exposure, time windows
- [Work with CDISC data](cdisc.md): the other usual tables, dataset by dataset
- [Finished tables of adverse events](../examples/adverse-events-overview.md), each with its program and its
  PDF, Word and RTF file
