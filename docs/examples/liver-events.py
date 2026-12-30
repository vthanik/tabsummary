"""Liver events

Patients with high liver values are followed closely. The treatment stops after a stopping event, and
continues under control after a monitoring event. The last two blocks describe only the patients with this
kind of event, and their percentages are based on them. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adliver = pd.read_csv("data/adliver.csv")
arms = ["Low Dose", "High Dose"]
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y", "TRT01A": arms}
)

words = {
    "STARTED": ["On treatment", "After treatment"],
    "RESOLVED": ["Yes", "No", "No follow-up"],
    "RESTART": ["Yes", "No"],
}


def details(kind, columns):
    return safety.summary(
        adliver,
        columns,
        where={"KIND": kind},
        levels={column: words[column] for column in columns},
        known=True,
        missing=False,
    ).stats(categories="n/N (%)")


started = {"STARTED": "Start of the event", "RESOLVED": "Resolved"}
table = ts.combine(
    {
        "Subjects with an event": safety.counts(
            adliver,
            flags={
                "Any liver event": {},
                "Stopping event": {"KIND": "Stopping"},
                "Monitoring event only": {"KIND": "Monitoring"},
            },
        ),
        "Stopping events": details(
            "Stopping", {**started, "RESTART": "Treatment started again"}
        ),
        "Monitoring events": details("Monitoring", started),
    }
).blank_lines()

report = tr.Report(table).title("Table 14.3.4.20", "Liver events", "Safety population")
report.save("liver-events.pdf", "liver-events.docx", "liver-events.rtf")
