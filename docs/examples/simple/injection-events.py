"""The first of the two tables, all events, step by step."""

import pandas as pd

import tabsummary as ts

injections = pd.read_csv("data/inj_doses.csv")  # one row for each injection
events = pd.read_csv("data/inj_events.csv")  # one row for each event
note = "Injections and highest grade: each subject is counted at the highest level."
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
table = each_injection.table(events)

# 100% is all injections
highest = table.add_count(
    rows={
        "Any event": {},
        "Grade 1": {"AETOXGR": 1},
        "Grade 2": {"AETOXGR": 2},
        "Grade 3": {"AETOXGR": 3},
    },
    per_subject={"AETOXGR": "highest"},
)

# 100% is all events
each_event = (
    table.add_count(
        id="EVENTID",
        rows={
            "Related to treatment": {"AEREL": "Y"},
            "Leading to discontinuation": {"STOPPED": "Y"},
        },
    )
    .add_count("AEOUT", id="EVENTID")
    .add_count("AETOXGR", id="EVENTID")
    .add_count("ONSET", id="EVENTID")
    .add_summary("ONSET", id="EVENTID")
    .add_count("DURATION", id="EVENTID")
    .add_summary("DURATION", id="EVENTID")
)
(
    ts.concat({"Injections and highest grade": highest, "Events": each_event})
    .replace_text({note: "Each injection is counted at the highest level."})
    .title(
        "Table 14.3.1.31",
        "Injection site events: injections and events",
        "Safety population",
    )
    .save("injection-events.pdf", "injection-events.xlsx")
)
