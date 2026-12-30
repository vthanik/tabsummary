"""Injection site events: size and effect on activities

Erythema with the largest area and its effect on daily activities, and nodules with their diameter. Each row
of the data is one event, so the statistics are those of events. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

injections = pd.read_csv("data/inj_doses.csv")
events = pd.read_csv("data/inj_events.csv").merge(injections[["INJID", "TRT01A"]])

erythema = ts.subject_data(
    events, id="EVENTID", by="TRT01A", where={"AEDECOD": "Injection site erythema"}
)
nodules = ts.subject_data(
    events, id="EVENTID", by="TRT01A", where={"AEDECOD": "Injection site nodule"}
)
activity = {
    "No interference": "No interference",
    "Minimal interference": "Minimal interference",
    "More than minimal interference": "Greater than minimal",
    "Unable to perform activities": "Unable to perform",
}

table = (
    erythema.summary(
        {
            "AREA": "Largest area (cm²)",
            "AREADAYS": "Area over time (cm² x days)",
            "DURATION": "Duration (days)",
            "ACTIVITY": "Effect on activities",
        },
        levels={"ACTIVITY": activity},
    )
    .show_n("{n} events")
    .blank_lines()
)
nodule = (
    nodules.summary(
        {
            "DIAMETER": "Largest diameter (cm)",
            "DURATION": "Duration (days)",
            "VISIBLE": "Visible at any time",
        },
        levels={"VISIBLE": {"Yes": "Y", "No": "N"}},
    )
    .show_n("{n} events")
    .blank_lines()
)

reports = [
    tr.Report(table).title(
        "Table 14.3.1.33", "Size of erythema at the injection site", "Safety population"
    ),
    tr.Report(nodule).title(
        "Table 14.3.1.34", "Size of nodules at the injection site", "Safety population"
    ),
]
tr.save(reports, "injection-size.pdf", "injection-size.docx", "injection-size.rtf")
