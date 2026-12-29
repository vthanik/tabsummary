"""Adverse events for 100 years of treatment

Patients on placebo stayed longer, so they had more time to get an adverse event. A rate allows for
that: the patients with the event, divided by the time until their first one.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRTDURD": "time on treatment"},
)

table = safety.counts(
    adae,
    {"AEBODSYS": "Class", "AEDECOD": "Term"},
    where={"TRTEMFL": "Y"},
    time_at_risk="TRTDURD",
    until="ASTDY",
    time_unit="days",
    per=100,
    across="stats",
    top_rows={"Any adverse event": "any"},
    at_least="12%",
).stats(["n", "Rate: {rate:.1f}"])

report = tr.Report(table).title(
    "Table 14.3.1.8", "Adverse events for 100 patient years", "Safety population"
)
report.save(
    "adverse-events-exposure.pdf",
    "adverse-events-exposure.docx",
    "adverse-events-exposure.rtf",
)
