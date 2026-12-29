"""Adverse events of one sex

A prostate problem is a problem of men. `at_risk=` takes only men as the 100% of that line, and `n/N`
shows it.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae,
    {"AEDECOD": "Term"},
    where={
        "TRTEMFL": "Y",
        "AEDECOD": ["Benign prostatic hyperplasia", "Pruritus", "Dizziness"],
    },
    at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}},
).stats(categories="n/N (%)")

report = tr.Report(table).title(
    "Table 14.3.1.7",
    "Adverse events that only some patients can have",
    "Safety population",
)
report.save(
    "adverse-events-men.pdf", "adverse-events-men.docx", "adverse-events-men.rtf"
)
