import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adliver = pd.read_csv("data/adliver.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y", "TRT01A": ["Low Dose", "High Dose"]},
)

table = safety.table(
    adliver,
    levels={
        "STARTED": ["On treatment", "After treatment"],
        "RESOLVED": ["Yes", "No", "No follow-up"],
        "RESTART": ["Yes", "No"],
    },
    labels={
        "STARTED": "Start of the event",
        "RESOLVED": "Resolved",
        "RESTART": "Treatment started again",
    },
)

# 100% is all subjects of the treatment
table = table.add_part("Subjects with an event")
table = table.add_count(label="Any liver event")
table = table.add_count(label="Stopping event", where={"KIND": "Stopping"})
table = table.add_count(label="Monitoring event only", where={"KIND": "Monitoring"})

# 100% is the subjects with a stopping event and a value
table = table.add_part("Stopping events", where={"KIND": "Stopping"})
table = table.add_count("STARTED", percent_of="non-missing")
table = table.add_count("RESOLVED", percent_of="non-missing")
table = table.add_count("RESTART", percent_of="non-missing")

# 100% is the subjects with a monitoring event and a value
table = table.add_part("Monitoring events", where={"KIND": "Monitoring"})
table = table.add_count("STARTED", percent_of="non-missing")
table = table.add_count("RESOLVED", percent_of="non-missing")

table = table.title("Table 14.3.4.20", "Liver events", "Safety population")
table.save(
    "liver-events.pdf", "liver-events.docx", "liver-events.rtf", "liver-events.xlsx"
)
