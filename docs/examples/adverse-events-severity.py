"""Adverse events by maximum severity

Each patient counts once under each term, at the worst severity. The three lines add up to the line
above them.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae,
    {"AEDECOD": "Term", "AESEV": "Severity"},
    where={"TRTEMFL": "Y"},
    highest="AESEV",
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    top_rows={"Any adverse event": "any"},
    at_least="12%",
)

report = tr.Report(table).title(
    "Table 14.3.1.4", "Adverse events by maximum severity", "Safety population"
)
report.save(
    "adverse-events-severity.pdf",
    "adverse-events-severity.docx",
    "adverse-events-severity.rtf",
)
