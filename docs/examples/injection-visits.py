"""Injection site events at each visit

For each monthly injection, the subjects who got it and the highest grade after it. 100% is the subjects with
an injection in this month. "Overall" has all months together, because `levels` can put a value into several
sections. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

injections = pd.read_csv("data/inj_doses.csv")  # one row for each injection
events = pd.read_csv("data/inj_events.csv")  # one row for each event
subjects = injections[["USUBJID", "TRT01A"]].drop_duplicates()
safety = ts.subject_data(subjects, id="USUBJID", by="TRT01A")
# the highest grade after each injection, 0 without an event
worst = events.groupby("INJID")["AETOXGR"].max().rename("GRADE").reset_index()
visits = injections.merge(worst, how="left").fillna({"GRADE": 0})
months = range(1, 7)
(
    safety.table(
        visits,
        sections="MONTH",
        total=True,
        percent_of=ts.WITH_RECORD,
        per_subject={"GRADE": "highest"},
        levels={
            "MONTH": {
                **{f"Month {month}": month for month in months},
                "Overall": [*months],
            }
        },
        labels={"MONTH": "Visit"},
        count_stats="n/N (%)",
    )
    .add_count(rows="Subjects with an injection", stats="n")
    .add_count(
        rows={
            "Any event": {"GRADE": ">=1"},
            "Grade 1": {"GRADE": 1},
            "Grade 2": {"GRADE": 2},
            "Grade 3": {"GRADE": 3},
        }
    )
    .section_labels(own_column=True)
    .column_labels(row_labels="Highest grade")
    .title(
        "Table 14.3.1.36",
        "Injection site events by visit and highest grade",
        "Safety population",
    )
    .save(
        "injection-visits.pdf",
        "injection-visits.docx",
        "injection-visits.rtf",
        "injection-visits.xlsx",
    )
)
