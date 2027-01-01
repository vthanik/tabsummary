"""Subject disposition with detailed reasons

Each `add_part` starts a block with its own heading: the study status, the reasons for withdrawal with the
details below each reason, and what became of the adverse events that led to withdrawal. 100% is always all
subjects of the treatment. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adds = pd.read_csv("data/adds.csv")  # one row for each subject and period
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# the last period of each subject
last = adds.sort_values("PERIODN").drop_duplicates("USUBJID", keep="last")
(
    safety.table(
        last,
        total=True,
        levels={
            "STATUS": ["Completed", "Ongoing", "Withdrawn"],
            "RELATED": {"Yes": "Y", "No": "N"},
            "OUTCOME": ["Non-fatal", "Fatal"],
        },
    )
    .add_part("Study status")
    .add_count("STATUS", label="")
    .add_part("Primary reason for withdrawal", where={"STATUS": "Withdrawn"})
    .add_count("SUBREAS", inside="REASON", sort="frequency", label="")
    .add_part("Withdrawal related to study treatment", where={"STATUS": "Withdrawn"})
    .add_count("REASON", inside="RELATED", label="")
    .add_part(
        "Outcome of adverse events that led to withdrawal",
        where={"REASON": "Adverse event"},
    )
    .add_count("OUTCOME", label="")
    .title(
        "Table 14.1.2.1",
        "Subject disposition and reasons for withdrawal",
        "Safety population",
    )
    .save(
        "disposition-reasons.pdf",
        "disposition-reasons.docx",
        "disposition-reasons.rtf",
        "disposition-reasons.xlsx",
    )
)
