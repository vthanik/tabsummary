"""Baseline characteristics of a randomized trial

CONSORT advises against significance tests of baseline characteristics, because in a randomized trial any
difference is due to chance. The standardized difference shows the balance between the groups in units of
the SD. Values above 0.1 are often taken as a sign of imbalance.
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
            "stage": "Disease stage",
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

report = tr.Report(table).title(
    "Table 2", "Baseline characteristics in the liver trial"
)
report.save("table-one-balance.pdf", "table-one-balance.docx", "table-one-balance.rtf")
