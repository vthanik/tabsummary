"""Disposition in each study period

Three tables with a block for each period: the status at its end, the reasons for withdrawal, and the
outcome of the adverse events that led to withdrawal. 100% is N, all patients of the treatment, also
those who did not enter the period. `layout="tabular"` gives the periods a column of their
own. The data of the periods are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adds = pd.read_csv("data/adds.csv")  # one row for each subject and period
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
levels = {
    "PERIOD": ["Titration", "Maintenance", "Follow-up"],
    "STATUS": ["Completed", "Withdrawn", "Ongoing"],
    "OUTCOME": ["Non-fatal", "Fatal"],
}
labels = {
    "PERIOD": "Period",
    "STATUS": "Status",
    "REASON": "Primary reason",
    "SUBREAS": "Detail",
    "OUTCOME": "Outcome",
}


def periods(where=None):
    return safety.table(
        adds,
        row_groups="PERIOD",
        where=where,
        levels=levels,
        labels=labels,
        layout={"PERIOD": "tabular"},
    ).page_breaks(keep_together="PERIOD")


tables = [
    periods()
    .add_count(rows="Entered")
    .add_count("STATUS")
    .title("Table 14.1.2.2", "Subject status in each period", "Safety population"),
    periods(where={"STATUS": "Withdrawn"})
    .add_count("SUBREAS", inside="REASON", sort="frequency")
    .title(
        "Table 14.1.2.3", "Reasons for withdrawal in each period", "Safety population"
    ),
    periods(where={"STATUS": "Withdrawn", "REASON": "Adverse event"})
    .add_count("OUTCOME")
    .title(
        "Table 14.1.2.4",
        "Outcome of adverse events that led to withdrawal",
        "Safety population",
    ),
]
tr.Report(tables).save(
    "disposition-periods.pdf",
    "disposition-periods.docx",
    "disposition-periods.rtf",
    "disposition-periods.xlsx",
)
