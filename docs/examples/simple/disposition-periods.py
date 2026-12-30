"""The first of the three tables, the status, step by step."""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adds = pd.read_csv("data/adds.csv")  # one row for each subject and period
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

# Everybody with a row entered the period, so each row counts twice:
# once as "Entered", and once with its status.
entered = pd.concat([adds.assign(STATUS="Entered"), adds])

table = safety.counts(
    entered,
    {"STATUS": "Status"},
    within="PERIOD",
    levels={
        "PERIOD": ["Titration", "Maintenance", "Follow-up"],
        "STATUS": ["Entered", "Completed", "Withdrawn", "Ongoing"],
    },
)
table = table.headings("column", names=["Period", "Status"]).blank_lines()

report = tr.Report(table).title(
    "Table 14.1.2.2", "Subject status in each period", "Safety population"
)
report.save("status-by-period.pdf")
