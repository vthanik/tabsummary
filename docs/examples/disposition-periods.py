"""Disposition in each study period

Three tables with a block for each period: the status at its end, the reasons for withdrawal, and the
outcome of the adverse events that led to withdrawal. `.headings("column")` gives the periods a column of
their own. The data of the periods are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adds = pd.read_csv("data/adds.csv")  # one row for each subject and period
periods = ["Titration", "Maintenance", "Follow-up"]
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={
        "PERIOD": periods,
        "STATUS": ["Entered", "Completed", "Withdrawn", "Ongoing"],
        "OUTCOME": ["Non-fatal", "Fatal"],
    },
)

# Everybody with a row entered the period, so each row counts twice: as entered and with its status.
entered = pd.concat([adds.assign(STATUS="Entered"), adds])
withdrawn = adds[adds["STATUS"] == "Withdrawn"]

status = safety.counts(entered, {"STATUS": "Status"}, within="PERIOD")
reasons = safety.counts(
    withdrawn,
    {"REASON": "Primary reason", "SUBREAS": "Detail"},
    within="PERIOD",
    missing=False,
)
events = withdrawn[withdrawn["REASON"] == "Adverse event"]
outcome = safety.counts(events, {"OUTCOME": "Outcome"}, within="PERIOD")
table = status

titles = {
    "Subject status in each period": status.headings(
        "column", names=["Period", "Status"]
    ),
    "Reasons for withdrawal in each period": reasons.headings(
        "column", names=["Period", "Primary reason"], levels=1
    ),
    "Outcome of adverse events that led to withdrawal": outcome.headings(
        "column", names=["Period", "Outcome"]
    ),
}
reports = [
    tr.Report(result.blank_lines())
    .title(f"Table 14.1.2.{number}", title, "Safety population")
    .page(keep_together=True)
    for number, (title, result) in enumerate(titles.items(), 2)
]
tr.save(
    reports,
    "disposition-periods.pdf",
    "disposition-periods.docx",
    "disposition-periods.rtf",
)
