"""Subject disposition with detailed reasons

Study status, then each reason for withdrawal with its details below it, then what became of the adverse
events that led to withdrawal. The first dictionary of `counts` names the levels from outside to inside. The
data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adds = pd.read_csv("data/adds.csv")  # one row for each subject and period
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}, total=True
)
last = adds.sort_values("PERIODN").drop_duplicates("USUBJID", keep="last")
withdrawn = {"STATUS": "Withdrawn"}

table = ts.combine(
    {
        "Study status": safety.counts(
            last,
            {"STATUS": "Status"},
            levels={"STATUS": ["Completed", "Ongoing", "Withdrawn"]},
        ),
        "Primary reason for withdrawal": safety.counts(
            last,
            {"REASON": "Reason", "SUBREAS": "Detail"},
            where=withdrawn,
            missing=False,
        ),
        "Withdrawal related to study treatment": safety.counts(
            last,
            {"RELATED": "Related", "REASON": "Reason"},
            where=withdrawn,
            levels={"RELATED": {"Yes": "Y", "No": "N"}},
        ),
        "Outcome of adverse events that led to withdrawal": safety.counts(
            last,
            {"OUTCOME": "Outcome"},
            where={"REASON": "Adverse event"},
            levels={"OUTCOME": ["Non-fatal", "Fatal"]},
        ),
    }
).blank_lines()

report = tr.Report(table).title(
    "Table 14.1.2.1",
    "Subject disposition and reasons for withdrawal",
    "Safety population",
)
report.save(
    "disposition-reasons.pdf", "disposition-reasons.docx", "disposition-reasons.rtf"
)
