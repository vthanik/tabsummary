"""Application site events, counted as events

The other tables count each patient once. This one describes the events: each row of the data is one
event, so a patient with three events counts three times. `id="row"` says so, and 100% is the number of
events. `levels` makes classes of the duration for `add_count`. `add_summary` takes the days themselves.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv").merge(adsl[["USUBJID", "TRT01A", "SAFFL"]])
events = adae[adae["AEDECOD"].str.startswith("Application site")].copy()
events["DURATION"] = events["AENDY"] - events["ASTDY"] + 1
each_event = ts.subject_data(
    events,
    id="row",  # one row for each event
    by="TRT01A",
    where={"SAFFL": "Y", "TRTEMFL": "Y"},
    levels={
        "TRT01A": ["Placebo", "Low Dose", "High Dose"],
        "AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"},
        "DURATION": {
            "1 to 7 days": "<=7",
            "8 to 30 days": ">7, <=30",
            "More than 30 days": ">30",
            "End not known": None,
        },
    },
    labels={
        "AESEV": "Severity",
        "ASTDY": "Day of onset",
        "DURATION": "Duration (days)",
    },
)
(
    each_event.table()
    .add_count("AESEV")
    .add_summary("ASTDY", "DURATION", stats=["n", "mean (sd)", "median (min, max)"])
    .add_count("DURATION", label="Duration in categories")
    .add_count(
        rows={
            "Probably related to the treatment": {"AEREL": "PROBABLE"},
            "Not resolved": {"AEOUT": "NOT RECOVERED/NOT RESOLVED"},
        }
    )
    .column_headings(n_text="{n} events")
    .add_footnote({"n": "number of events"})
    .title("Table 14.3.1.9", "Application site events", "Safety population")
    .save(
        "application-site-events.pdf",
        "application-site-events.docx",
        "application-site-events.rtf",
        "application-site-events.xlsx",
    )
)
