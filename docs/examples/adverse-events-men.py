"""Adverse events in one sex only

Only men can have a prostate disorder. `at_risk` restricts the denominator of that row to men, and `n/N`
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
    {"AEDECOD": "Preferred term"},
    where={
        "TRTEMFL": "Y",
        "AEDECOD": ["Benign prostatic hyperplasia", "Pruritus", "Dizziness"],
    },
    at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}},
).stats(categories="n/N (%)")

report = tr.Report(table).title(
    "Table 14.3.1.7",
    "Adverse events with a restricted population at risk",
    "Safety population",
)
report.save(
    "adverse-events-men.pdf", "adverse-events-men.docx", "adverse-events-men.rtf"
)
