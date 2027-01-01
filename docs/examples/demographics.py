"""Demographics and baseline characteristics

The characteristics of the patients by treatment and in total, in the usual layout of a clinical trial.
`n (missing)` prints the number of patients with a value, and in brackets those without one. 100% is N.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
stats = ["n (missing)", "mean (sd)", "median", "min, max"]
(
    safety.table(
        total=True,
        levels={
            "AGEGR1": {"18 to 64": "18-64", "65 or older": ">64"},
            "SEX": {"Female": "F", "Male": "M"},
        },
        labels={
            "AGE": "Age (years)",
            "AGEGR1": "Age group",
            "SEX": "Sex",
            "RACE": "Race",
            "BMIBL": "Body mass index",
        },
    )
    .add_summary("AGE", stats=stats)
    .add_count("AGEGR1", "SEX")
    .add_count("RACE", sort="frequency")
    .add_summary("BMIBL", stats=stats)
    .title(
        "Table 14.1.5", "Demographics and baseline characteristics", "Safety population"
    )
    .save(
        "demographics.pdf", "demographics.docx", "demographics.rtf", "demographics.xlsx"
    )
)
