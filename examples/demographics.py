"""Demographics and baseline characteristics

The characteristics of the patients by treatment and in total, in the usual layout of a clinical trial.
`n (missing)` prints the number of patients with a value, and in brackets those without one. 100% is N.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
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
        summary_stats=["n (missing)", "mean (sd)", "median", "min, max"],
    )
    .add_summary("AGE")
    .add_count("AGEGR1", "SEX")
    .add_count("RACE", sort=ts.FREQUENCY)
    .add_summary("BMIBL")
    .title(
        "Table 14.1.5", "Demographics and baseline characteristics", "Safety population"
    )
    .save(
        "demographics.pdf", "demographics.docx", "demographics.rtf", "demographics.xlsx"
    )
)
