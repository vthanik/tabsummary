"""The first of the two tables, all events, step by step."""

import pandas as pd

import tabsummary as ts

injections = pd.read_csv("data/inj_doses.csv")  # one row for each injection
events = pd.read_csv("data/inj_events.csv")  # one row for each event
note = "Each subject is counted at the highest level."
each_injection = ts.subject_data(
    injections,
    id="INJID",
    by="TRT01A",
    levels={
        "AEOUT": ["Recovered", "Recovering", "Not recovered"],
        "AETOXGR": {"Grade 1": 1, "Grade 2": 2, "Grade 3": 3},
        "ONSET": {"1 to 7": "<=7", "8 to 14": ">=8, <=14", "More than 14": ">14"},
        "DURATION": {
            "1 to 7": "<=7",
            "8 to 30": ">=8, <=30",
            "More than 30": ">30",
            "Not known": None,
        },
    },
    labels={
        "AEOUT": "Outcome",
        "AETOXGR": "Grade",
        "ONSET": "Start after the injection (days)",
        "DURATION": "Duration (days)",
    },
)
(
    each_injection.table(events)
    .add_part("Injections and highest grade", per_subject={"AETOXGR": "highest"})
    .add_count(label="Any event")
    .add_count("AETOXGR", label="")
    # below, each event counts
    .add_part("Events", id="EVENTID")
    .add_count(
        rows={
            "Related to treatment": {"AEREL": "Y"},
            "Leading to discontinuation": {"STOPPED": "Y"},
        }
    )
    .add_count("AEOUT", "AETOXGR")
    .add_count("ONSET", label="Start after the injection, class (days)")
    .add_summary("ONSET")
    .add_count("DURATION", label="Duration, class (days)")
    .add_summary("DURATION")
    .texts({note: note.replace("subject", "injection")})
    .title(
        "Table 14.3.1.31",
        "Injection site events: injections and events",
        "Safety population",
    )
    .save("injection-events.pdf", "injection-events.xlsx")
)
