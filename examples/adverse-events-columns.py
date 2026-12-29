"""Adverse events: patients and events in separate columns

Each treatment has two columns: the number of patients with the event, and the number of events. A patient
counts once per row, but every event of the patient counts in the second column.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae,
    {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    where={"TRTEMFL": "Y"},
    top_rows={"Any adverse event": "any"},
    at_least="8%",
    across="stats",
).stats(categories=["n (%)", "events"])

report = tr.Report(table).title(
    "Table 14.3.1.3", "Adverse events: patients and events", "Safety population"
)
report.save(
    "adverse-events-columns.pdf",
    "adverse-events-columns.docx",
    "adverse-events-columns.rtf",
)
