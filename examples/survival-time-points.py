"""Progression-free survival at fixed time points

The percentage of patients alive without progression at 6, 9 and 12 months, with the quartiles and the
median follow-up. Each confidence interval has its own row. The last row compares the treatments at 12
months.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)

table = (
    efficacy.survival(
        adtte,
        time={"AVAL": "Progression-free survival (months)"},
        event={"CNSR": 0},
        where={"PARAMCD": "PFS"},
        at=[6, 9, 12],
    )
    .stats(
        [
            "events (%)", "censored (%)", "q1", "ci", "median", "ci", "q3", "ci",
            "follow-up", "ci", "event-free", "ci",
        ]
    )
    .compare("Chemotherapy", "difference at 12 (ci)")  # New drug minus Chemotherapy
)

report = tr.Report(table).title(
    "Table 14.2.4", "Progression-free survival at fixed time points", "Full analysis set"
)
report.save(
    "survival-time-points.pdf", "survival-time-points.docx", "survival-time-points.rtf"
)
