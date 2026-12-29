"""Exposure-adjusted incidence of adverse events

Patients on placebo were treated for longer, so they had more time to develop an adverse event. The
exposure-adjusted incidence rate accounts for this: the number of patients with the event, divided by the
total time to the first event.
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
    {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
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
    "Table 14.3.1.8", "Adverse events per 100 patient-years", "Safety population"
)
report.save(
    "adverse-events-exposure.pdf",
    "adverse-events-exposure.docx",
    "adverse-events-exposure.rtf",
)
