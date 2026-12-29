"""Baseline and response in one table

Who the patients are and how they did, on one page. Your own headings stand above each part, and
the numbers of patients stand once at the top.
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
table = ts.combine({"At the start": start, "At the end": response})

report = tr.Report(table).title("Table 11", "Baseline characteristics and response")
report.save("combined.pdf", "combined.docx", "combined.rtf")
