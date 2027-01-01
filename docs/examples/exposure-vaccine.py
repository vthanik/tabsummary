"""Vaccine: doses received

How many doses each subject received, and how many subjects received each dose. 100% is all subjects of the
group. The first part counts the subjects, and the second part has its own `data`, with one row for each
dose. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
doses = pd.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
# 0 for a subject without a dose
number = doses.groupby("USUBJID").size().rename("DOSES").reset_index()
adsl = adsl.merge(number, how="left").fillna({"DOSES": 0})
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)
(
    vaccinated.table(total=True)
    .add_part("Number of doses")
    .add_count(
        rows={
            "No dose": {"DOSES": "<1"},
            "Exactly 1 dose": {"DOSES": 1},
            "Exactly 2 doses": {"DOSES": 2},
            "At least 1 dose": {"DOSES": ">=1"},
        }
    )
    .add_part("Dose received", data=doses)
    .add_count("DOSE", label="")
    .title("Table 14.1.8.7", "Doses received", "All randomized subjects")
    .save(
        "exposure-vaccine.pdf",
        "exposure-vaccine.docx",
        "exposure-vaccine.rtf",
        "exposure-vaccine.xlsx",
    )
)
