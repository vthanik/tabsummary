"""Enrollment by country and site

The sites are listed below their country, the largest first. `counts` uses `adsl` itself, which has one
row per patient.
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

table = randomized.counts(adsl, {"COUNTRY": "Country", "SITEID": "Site"})

report = tr.Report(table).title(
    "Table 14.1.1", "Enrollment by country and site", "All randomized patients"
)
report.save("enrolment.pdf", "enrolment.docx", "enrolment.rtf")
