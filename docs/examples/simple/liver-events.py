import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adliver = pd.read_csv("data/adliver.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y", "TRT01A": ["Low Dose", "High Dose"]},
)

subjects = safety.counts(
    adliver,
    flags={
        "Any liver event": {},
        "Stopping event": {"KIND": "Stopping"},
        "Monitoring event only": {"KIND": "Monitoring"},
    },
)
stopping = safety.summary(
    adliver,
    {
        "STARTED": "Start of the event",
        "RESOLVED": "Resolved",
        "RESTART": "Treatment started again",
    },
    where={"KIND": "Stopping"},
    levels={
        "STARTED": ["On treatment", "After treatment"],
        "RESOLVED": ["Yes", "No", "No follow-up"],
        "RESTART": ["Yes", "No"],
    },
    known=True,
    missing=False,
).stats(categories="n/N (%)")
monitoring = safety.summary(
    adliver,
    {"STARTED": "Start of the event", "RESOLVED": "Resolved"},
    where={"KIND": "Monitoring"},
    levels={
        "STARTED": ["On treatment", "After treatment"],
        "RESOLVED": ["Yes", "No", "No follow-up"],
    },
    known=True,
    missing=False,
).stats(categories="n/N (%)")

table = ts.combine(
    {
        "Subjects with an event": subjects,
        "Stopping events": stopping,
        "Monitoring events": monitoring,
    }
).blank_lines()

report = tr.Report(table).title("Table 14.3.4.20", "Liver events", "Safety population")
report.save("liver-events.pdf")
