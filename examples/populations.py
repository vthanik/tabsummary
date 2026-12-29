"""Analysis populations

The number of randomized patients in each population. Each row is a condition on `adsl`, and the
denominator is all randomized patients.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
randomized = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"RANDFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
    total="All patients",
)

table = randomized.counts(
    adsl,
    flags={
        "Randomized": {"RANDFL": "Y"},
        "Safety population": {"SAFFL": "Y"},
        "Efficacy population": {"EFFFL": "Y"},
        "Not in the efficacy population": {"EFFFL": "N"},
        "Completed the study": {"EOSSTT": "COMPLETED"},
    },
)

report = tr.Report(table).title(
    "Table 14.1.4", "Analysis populations", "All randomized patients"
)
report.save("populations.pdf", "populations.docx", "populations.rtf")
