"""Baseline and response in one table

`ts.concat` puts small tables below each other, each with a line above it. They share the columns and their N.
100% is N, so patients whose response was not evaluable count too. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)
table = patients.table(
    levels={
        "SEX": {"Women": "F", "Men": "M"},
        "BOR": {
            "Complete response": "CR",
            "Partial response": "PR",
            "Stable disease": "SD",
            "Progressive disease": "PD",
            "Not evaluable": "NE",
        },
    },
    labels={"AGE": "Age (years)", "SEX": "Sex"},
)
(
    ts.concat(
        {
            "Baseline": table.add_summary("AGE", stats="mean (sd)").add_count("SEX"),
            "Best response": table.add_count("BOR", label=False),
        }
    )
    .theme("journal")
    .title("Table 11", "Baseline characteristics and response")
    .save("combined.pdf", "combined.docx", "combined.rtf", "combined.xlsx")
)
