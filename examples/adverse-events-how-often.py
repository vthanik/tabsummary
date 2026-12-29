"""How often patients had an adverse event

pandas counts the events of each patient, and `summary` puts the patients into classes. A patient
without an event has no row in `adae`, so the number is empty and becomes 0.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")

events = adae[adae["TRTEMFL"] == "Y"]
itch = events[events["AEDECOD"].isin(["Pruritus", "Application site pruritus"])]
for name, rows in {"EVENTS": events, "ITCH": itch}.items():
    adsl[name] = adsl["USUBJID"].map(rows["USUBJID"].value_counts()).fillna(0)

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
classes = {"None": 0, "1": 1, "2 or 3": [2, 3], "4 or more": ">=4"}

table = safety.summary(
    {"EVENTS": "Adverse events", "ITCH": "Events of itching"},
    levels={"EVENTS": classes, "ITCH": classes},
)

report = tr.Report(table).title(
    "Table 14.3.1.9", "Number of adverse events for each patient", "Safety population"
)
report.save(
    "adverse-events-how-often.pdf",
    "adverse-events-how-often.docx",
    "adverse-events-how-often.rtf",
)
