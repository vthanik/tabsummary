"""Adverse event rate per 100 patient-years, all events

This rate counts every event, including repeated events in the same patient. It is the number of events
divided by the total time on treatment of the group, in patient-years.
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
    where={"SAFFL": "Y", "TRTDURD": ">0"},
    labels={"TRTDURD": "time on treatment"},
)

table = safety.counts(
    adae,
    {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    where={"TRTEMFL": "Y"},
    time_at_risk="TRTDURD",
    time_unit="days",
    per=100,
    across="stats",
    sort="events",
    at_least="12%",
).stats(["events", "Patient-years: years", "Rate: {event rate:.1f}"])

report = tr.Report(table).title(
    "Table 14.3.1.11",
    "All adverse events per 100 patient-years",
    "Treated patients with a known time on treatment",
)
report.save(
    "adverse-events-event-rate.pdf",
    "adverse-events-event-rate.docx",
    "adverse-events-event-rate.rtf",
)
