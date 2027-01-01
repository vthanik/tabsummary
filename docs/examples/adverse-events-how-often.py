"""Number of adverse events per patient

How many patients had no event, one event, or several? pandas counts the events of each patient, and
`levels` makes classes of these numbers. Patients without an event have no row in `adae`, so `fillna(0)`
gives them the number 0. 100% is N.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
events = adae[adae["TRTEMFL"] == "Y"]
itch = events[events["AEDECOD"].isin(["Pruritus", "Application site pruritus"])]
for name, rows in {"EVENTS": events, "ITCH": itch}.items():
    adsl[name] = adsl["USUBJID"].map(rows["USUBJID"].value_counts()).fillna(0)
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
classes = {"None": 0, "1": 1, "2 or 3": [2, 3], "4 or more": ">=4"}
(
    safety.table(
        levels={"EVENTS": classes, "ITCH": classes},
        labels={"EVENTS": "Adverse events", "ITCH": "Pruritus events"},
    )
    .add_count("EVENTS", "ITCH")
    .title(
        "Table 14.3.1.9", "Number of adverse events per patient", "Safety population"
    )
    .save(
        "adverse-events-how-often.pdf",
        "adverse-events-how-often.docx",
        "adverse-events-how-often.rtf",
        "adverse-events-how-often.xlsx",
    )
)
