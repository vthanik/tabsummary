"""Baseline and response in one table

Baseline characteristics and response on one page. Each section has its own heading, and the group sizes
are shown once at the top.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)

start = patients.summary(
    {"AGE": "Age (years)", "SEX": "Sex"}, levels={"SEX": {"Women": "F", "Men": "M"}}
).stats("mean (sd)")
response = patients.summary(
    {"BOR": "Best response"}, levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]}
)
table = ts.combine({"Baseline": start, "Response": response})

report = tr.Report(table).title("Table 11", "Baseline characteristics and response")
report.save("combined.pdf", "combined.docx", "combined.rtf")
