"""Adverse events by time on treatment

Patients whose first event occurred within 4 weeks, within 12 weeks, or at any time. The periods are
cumulative, so the numbers increase from left to right.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae,
    {"AEDECOD": "Preferred term", "ASTDY": "Period"},
    where={"TRTEMFL": "Y"},
    across="levels",
    levels={"ASTDY": {"4 weeks": "<=28", "12 weeks": "<=84", "Any time": ">=1"}},
    top_rows={"Any adverse event": "any"},
    at_least="12%",
)

report = (
    tr.Report(table)
    .title("Table 14.3.1.8", "Adverse events by time on treatment", "Safety population")
    .page(font_size=8)
)
report.save(
    "adverse-events-time.pdf", "adverse-events-time.docx", "adverse-events-time.rtf"
)
