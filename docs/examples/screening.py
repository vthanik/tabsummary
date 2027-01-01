"""Screening

All screened patients, from the first visit to the end of the study. Treatment is assigned only at
randomization, so the table has a single column. In every row, 100% is all screened patients.
"""

import pandas as pd

import tabsummary as ts

adscreen = pd.read_csv("data/adscreen.csv")
adscreen["RANDFL"] = adscreen["RANDDT"].notna().map({True: "Y", False: "N"})
(
    ts.table(
        adscreen,
        id="USUBJID",
        levels={
            "RANDFL": {"Not randomized": "N", "Randomized": "Y"},
            "EOSSTT": {
                "Completed the study": "COMPLETED",
                "Discontinued": "DISCONTINUED",
            },
        },
        labels={"RANDFL": "Status", "EOSSTT": "End of study", "DCSREAS": "Reason"},
    )
    .add_count("DCSREAS", inside=["RANDFL", "EOSSTT"], sort="frequency")
    .column_headings({"All subjects": "Screened"})
    .title("Table 14.1.1", "Screening and randomization", "All screened patients")
    .save("screening.pdf", "screening.docx", "screening.rtf", "screening.xlsx")
)
