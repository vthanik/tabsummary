"""Vaccine: doses received

How many doses each subject received, and the subjects who received each dose. The first part needs one row
for each subject, the second one row for each dose. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
doses = pd.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
number = doses.groupby("USUBJID").size().rename("DOSES").reset_index()
adsl = adsl.merge(number, how="left").fillna({"DOSES": 0})
vaccinated = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    levels={"TRT01A": ["Vaccine", "Placebo"]},
    total=True,
)

table = ts.combine(
    {
        "Number of doses": vaccinated.counts(
            adsl,
            flags={
                "No dose": {"DOSES": "<1"},
                "Exactly 1 dose": {"DOSES": 1},
                "Exactly 2 doses": {"DOSES": 2},
                "At least 1 dose": {"DOSES": ">=1"},
            },
        ),
        "Dose received": vaccinated.counts(doses, {"DOSE": "Dose"}, sort="alphabet"),
    }
).blank_lines()

report = tr.Report(table).title(
    "Table 14.1.8.7", "Doses received", "All randomized subjects"
)
report.save("exposure-vaccine.pdf", "exposure-vaccine.docx", "exposure-vaccine.rtf")
