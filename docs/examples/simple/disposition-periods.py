import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adds = pd.read_csv("data/adds.csv")  # one row for each subject and period
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
periods = ["Titration", "Maintenance", "Follow-up"]

# First table: everybody with a row entered the period, then a row for each status
status = (
    safety.table(
        adds,
        row_groups="PERIOD",
        levels={"PERIOD": periods, "STATUS": ["Completed", "Withdrawn", "Ongoing"]},
        labels={"PERIOD": "Period", "STATUS": "Status"},
        layout={"PERIOD": "tabular"},
    )
    .add_count(rows="Entered")
    .add_count("STATUS")  # the periods in a column of their own
    .page_breaks(keep_together="PERIOD")
    .title("Table 14.1.2.2", "Subject status in each period", "Safety population")
)

# Second table: the details stand inside their reason
reasons = (
    safety.table(
        adds,
        row_groups="PERIOD",
        where={"STATUS": "Withdrawn"},
        levels={"PERIOD": periods},
        labels={"PERIOD": "Period", "REASON": "Primary reason", "SUBREAS": "Detail"},
        layout={"PERIOD": "tabular"},
    )
    .add_count("SUBREAS", inside="REASON", sort="frequency")
    .page_breaks(keep_together="PERIOD")
    .title(
        "Table 14.1.2.3", "Reasons for withdrawal in each period", "Safety population"
    )
)

# Third table: only the withdrawals because of an adverse event
outcome = (
    safety.table(
        adds,
        row_groups="PERIOD",
        where={"STATUS": "Withdrawn", "REASON": "Adverse event"},
        levels={"PERIOD": periods, "OUTCOME": ["Non-fatal", "Fatal"]},
        labels={"PERIOD": "Period", "OUTCOME": "Outcome"},
        layout={"PERIOD": "tabular"},
    )
    .add_count("OUTCOME")
    .page_breaks(keep_together="PERIOD")
    .title(
        "Table 14.1.2.4",
        "Outcome of adverse events that led to withdrawal",
        "Safety population",
    )
)

# All three in one file
tr.Report([status, reasons, outcome]).save(
    "disposition-periods.pdf",
    "disposition-periods.docx",
    "disposition-periods.rtf",
    "disposition-periods.xlsx",
)
