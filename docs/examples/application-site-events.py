"""Application site events, counted as events

The other tables count each patient once. This one describes the events: each row of the data is one event,
so a patient with three events counts three times. An event number takes the place of the subject in `id`.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv").merge(adsl[["USUBJID", "TRT01A", "SAFFL"]])

events = adae[adae["AEDECOD"].str.startswith("Application site")].copy()
events["EVENT"] = range(len(events))
events["DURATION"] = events["AENDY"] - events["ASTDY"] + 1
events["LENGTH"] = events["DURATION"]
each_event = ts.subject_data(
    events, id="EVENT", by="TRT01A", where={"SAFFL": "Y", "TRTEMFL": "Y"}
)

table = (
    each_event.summary(
        {
            "AESEV": "Severity",
            "ASTDY": "Day of onset",
            "DURATION": "Duration (days)",
            "LENGTH": "Duration in categories",
        },
        flags={
            "Probably related to the treatment": {"AEREL": "PROBABLE"},
            "Not resolved": {"AEOUT": "NOT RECOVERED/NOT RESOLVED"},
        },
        levels={
            "TRT01A": ["Placebo", "Low Dose", "High Dose"],
            "AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"},
            "LENGTH": {
                "1 to 7 days": "<=7",
                "8 to 30 days": ">7, <=30",
                "More than 30 days": ">30",
                "End not known": None,
            },
        },
    )
    .stats(["n", "mean (sd)", "median (min, max)"])
    .texts({"N = {n}": "{n} events"})
    .abbreviations({"n": "number of events"})
)

report = (
    tr.Report(table)
    .title("Table 14.3.1.9", "Application site events", "Safety population")
    .footnote(
        "Each event is counted, also if one patient had several.", position="first"
    )
)
report.save(
    "application-site-events.pdf",
    "application-site-events.docx",
    "application-site-events.rtf",
)
