"""Adverse events: patients and events

Each cell shows the number of patients and the number of events. In the high dose group, 25 patients had
36 events of pruritus.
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
    where={"TRTEMFL": "Y"},
    top_rows={"Any adverse event": "any"},
    at_least="8%",
).stats(categories="n (%) [events]")

report = tr.Report(table).title(
    "Table 14.3.1.3", "Adverse events: patients and events", "Safety population"
)
report.save(
    "adverse-events-subjects-events.pdf",
    "adverse-events-subjects-events.docx",
    "adverse-events-subjects-events.rtf",
)
