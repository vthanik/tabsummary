"""Injection site events: each subject

The subjects with an event, the kinds of events, the highest grade of each subject, and how many events a
subject had. 100% is all subjects of the treatment. The last part has its own `data`, with one row for each
subject. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

injections = pd.read_csv("data/inj_doses.csv")
events = pd.read_csv("data/inj_events.csv")  # one row for each event
subjects = injections[["USUBJID", "TRT01A"]].drop_duplicates()
# the number of events of each subject, also 0
number = events.groupby("USUBJID").size().rename("EVENTS").reset_index()
subjects = subjects.merge(number, how="left").fillna({"EVENTS": 0})
safety = ts.subject_data(subjects, id="USUBJID", by="TRT01A")
(
    safety.table(
        events,
        total=True,
        levels={
            "AETOXGR": {"Grade 1": 1, "Grade 2": 2, "Grade 3": 3},
            "EVENTS": {"0": 0, "1": 1, "2": 2, "3": 3, "4 or more": ">=4"},
        },
        labels={"EVENTS": "Statistics"},
    )
    .add_count(
        rows={
            "Any injection site event": {},
            "Serious": {"AESER": "Y"},
            "Related to treatment": {"AEREL": "Y"},
            "Leading to discontinuation of treatment": {"STOPPED": "Y"},
        }
    )
    .add_part("Kind of event")
    .add_count("AEDECOD", sort="frequency", label="")
    .add_part("Highest grade", per_subject={"AETOXGR": "highest"})
    .add_count("AETOXGR", label="")
    .add_part("Events for each subject", data=subjects)
    .add_count("EVENTS", label="Number of events")
    .add_summary("EVENTS")
    .title("Table 14.3.1.35", "Injection site events: subjects", "Safety population")
    .save(
        "injection-subjects.pdf",
        "injection-subjects.docx",
        "injection-subjects.rtf",
        "injection-subjects.xlsx",
    )
)
