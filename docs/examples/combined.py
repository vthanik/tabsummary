"""Baseline and response in one table

Baseline characteristics and response in one table. `add_part` starts a section with its own heading,
and all sections share the columns and their N. 100% is N, so patients whose response was not evaluable
count too. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)
(
    patients.table(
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
    .add_part("Baseline")
    .add_summary("AGE", stats="mean (sd)")
    .add_count("SEX")
    .add_part("Best response")
    .add_count("BOR", label="")
    .title("Table 11", "Baseline characteristics and response")
    .save("combined.pdf", "combined.docx", "combined.rtf", "combined.xlsx")
)
