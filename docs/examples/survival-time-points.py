"""Progression-free survival at fixed time points

The percentage of patients alive without progression at 6, 9 and 12 months, with the quartiles and the
median follow-up. Each `"ci"` in `stats` belongs to the statistic before it and has its own row. The last row
compares the treatments at 12 months.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"ITTFL": "Y"})
(
    efficacy.table(
        adtte,
        where={"PARAMCD": "PFS"},
        labels={"AVAL": "Progression-free survival (months)"},
    )
    .add_survival(
        time="AVAL",
        time_unit="months",
        event={"CNSR": 0},
        times=[6, 9, 12],
        stats=[
            "events (%)",
            "censored (%)",
            "q1",
            "ci",
            "median",
            "ci",
            "q3",
            "ci",
            "follow-up",
            "ci",
            "event-free",
            "ci",
        ],
    )
    .add_comparison("difference at 12 (ci)", reference="Chemotherapy")
    .title(
        "Table 14.2.4",
        "Progression-free survival at fixed time points",
        "Full analysis set",
    )
    .save(
        "survival-time-points.pdf",
        "survival-time-points.docx",
        "survival-time-points.rtf",
        "survival-time-points.xlsx",
    )
)
