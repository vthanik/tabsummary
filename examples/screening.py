"""Screening

All screened patients, from the first visit to the end of the study. Treatment is assigned only at
randomization, so the table has a single column.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adscreen = pd.read_csv("data/adscreen.csv")
adscreen["RANDFL"] = adscreen["RANDDT"].notna().map({True: "Y", False: "N"})

table = ts.counts(
    adscreen,
    {"RANDFL": "Status", "EOSSTT": "End of study", "DCSREAS": "Reason"},
    id="USUBJID",
    missing=False,
    levels={
        "RANDFL": {"Not randomized": "N", "Randomized": "Y"},
        "EOSSTT": {"Completed the study": "COMPLETED", "Discontinued": "DISCONTINUED"},
    },
    at_least=1,
).texts({"All": "Screened"})

report = tr.Report(table).title(
    "Table 14.1.1", "Screening and randomization", "All screened patients"
)
report.save("screening.pdf", "screening.docx", "screening.rtf")
