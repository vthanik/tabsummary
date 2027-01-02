"""Baseline characteristics of a randomized trial

CONSORT advises against significance tests of baseline characteristics, because in a randomized trial any
difference is due to chance. The standardized difference shows the balance between the groups in units of
the SD. Values above 0.1 or below -0.1 are often taken as a sign of imbalance.
"""

import pandas as pd

import tabsummary as ts

liver = pd.read_csv("data/liver.csv")
(
    ts.table(
        liver,
        one_row_per_subject=True,
        columns="treatment",
        summary_stats="mean (sd)",
        levels={"treatment": ["Placebo", "Drug"]},
        labels={
            "age": "Age (years)",
            "sex": "Sex",
            "stage": "Disease stage",
            "albumin": "Albumin (g/dL)",
            "bilirubin": "Bilirubin (mg/dL)",
        },
    )
    .add_summary("age")
    .add_count("sex", "stage")
    .add_summary("albumin", "bilirubin")
    .precision(sd="data+1")
    .add_comparison("standardized difference", reference="Placebo")
    .theme("journal")
    .title("Table 2", "Baseline characteristics in the liver trial")
    .save(
        "table-one-balance.pdf",
        "table-one-balance.docx",
        "table-one-balance.rtf",
        "table-one-balance.xlsx",
    )
)
