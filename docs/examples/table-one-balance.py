"""Baseline characteristics of a randomized trial

CONSORT asks for no p-values here: chance made the groups, so every difference is chance. The
standardized difference says how alike they are, in units of the SD. Many readers call more than 0.1
unequal.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

liver = pd.read_csv("data/liver.csv")

table = (
    ts.summary(
        liver,
        {
            "age": "Age (years)",
            "sex": "Sex",
            "stage": "Stage of the disease",
            "albumin": "Albumin (g/dL)",
            "bilirubin": "Bilirubin (mg/dL)",
        },
        by="treatment",
        levels={"treatment": ["Placebo", "Drug"], "stage": [1, 2, 3, 4]},
    )
    .stats("mean (sd)")
    .precision(sd="data+1")
    .compare("Placebo", "standardized difference")
)

report = tr.Report(table).title("Table 2", "Patients of the liver trial at the start")
report.save("table-one-balance.pdf", "table-one-balance.docx", "table-one-balance.rtf")
