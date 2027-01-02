"""Injection site events: each subject

The subjects with an event, the kinds of events, the highest grade of each subject, and how many events a
subject had. 100% is all subjects of the treatment. The last block has its own `data`, with one row for each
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
with_event = (
    safety.table(
        events,
        total=True,
        levels={"AETOXGR": {"Grade 1": 1, "Grade 2": 2, "Grade 3": 3}},
    )
    .add_count(
        rows={
            "Any injection site event": {},
            "Any serious event": {"AESER": "Y"},
            "Any event related to treatment": {"AEREL": "Y"},
            "Any event leading to discontinuation": {"STOPPED": "Y"},
        }
    )
    .add_count("AEDECOD", label="Kind of event", sort=ts.FREQUENCY)
    .add_count("AETOXGR", label="Highest grade", per_subject={"AETOXGR": "highest"})
)
number_of_events = (
    safety.table(
        subjects,
        total=True,
        levels={"EVENTS": {"0": 0, "1": 1, "2": 2, "3": 3, "4 or more": ">=4"}},
        labels={"EVENTS": "Number of events"},
    )
    .add_count("EVENTS")
    .add_summary("EVENTS")
)
(
    ts.concat({"": with_event, "Events for each subject": number_of_events})
    .title("Table 14.3.1.35", "Injection site events: subjects", "Safety population")
    .save(
        "injection-subjects.pdf",
        "injection-subjects.docx",
        "injection-subjects.rtf",
        "injection-subjects.xlsx",
    )
)
