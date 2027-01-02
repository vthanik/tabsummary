import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adds = pl.read_csv("data/adds.csv")  # one row for each subject and period
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# the last period of each subject
last = adds.sort("PERIODN").unique("USUBJID", keep="last")
withdrawn = {"STATUS": "Withdrawn"}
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
    .add_count("STATUS", label="Study status")
    .add_count(
        "SUBREAS",
        inside="REASON",
        label="Primary reason for withdrawal",
        where=withdrawn,
        sort=ts.FREQUENCY,
    )
    .add_count(
        "REASON",
        inside="RELATED",
        label="Withdrawal related to study treatment",
        where=withdrawn,
    )
    .add_count(
        "OUTCOME",
        label="Outcome of adverse events that led to withdrawal",
        where={"REASON": "Adverse event"},
    )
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
