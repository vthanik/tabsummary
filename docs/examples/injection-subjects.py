"""Injection site events: each subject

The subjects with an event, the kinds of events, the highest grade of each subject, and how many events a
subject had. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

injections = pd.read_csv("data/inj_doses.csv")
events = pd.read_csv("data/inj_events.csv")  # one row for each event
subjects = injections[["USUBJID", "TRT01A"]].drop_duplicates()
number = events.groupby("USUBJID").size().rename("EVENTS").reset_index()
subjects = subjects.merge(number, how="left").fillna({"EVENTS": 0})
subjects["GROUP"] = subjects["EVENTS"]
safety = ts.subject_data(subjects, id="USUBJID", by="TRT01A", total=True)

table = (
    ts.combine(
        {
            "": safety.counts(
                events,
                flags={
                    "Any injection site event": {},
                    "Serious": {"AESER": "Y"},
                    "Related to treatment": {"AEREL": "Y"},
                    "Leading to discontinuation of treatment": {"STOPPED": "Y"},
                },
            ),
            "Kind of event": safety.counts(events, {"AEDECOD": "Event"}),
            "Highest grade": safety.counts(
                events,
                {"AETOXGR": "Grade"},
                highest="AETOXGR",
                levels={"AETOXGR": {"Grade 1": 1, "Grade 2": 2, "Grade 3": 3}},
            ),
            "Events for each subject": safety.summary(
                {"GROUP": "Number of events", "EVENTS": "Statistics"},
                levels={"GROUP": {"0": 0, "1": 1, "2": 2, "3": 3, "4 or more": ">=4"}},
            ),
        }
    )
    # The heading "Highest grade" says it.
    .texts({"Each subject is counted at the highest level.": ""})
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.3.1.35", "Injection site events: subjects", "Safety population"
)
report.save(
    "injection-subjects.pdf", "injection-subjects.docx", "injection-subjects.rtf"
)
