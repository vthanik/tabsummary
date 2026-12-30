"""Fever after vaccination, by temperature

The highest temperature of each subject within 7 days after each dose, in ranges and above limits. The
ranges in `flags` may overlap, because each row is a question of its own. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
diary = pd.read_csv(
    "data/vax_diary.csv"
)  # one row for each subject, dose, reaction and day
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)

fever = diary[diary["REACTION"] == "Fever"]
fever = pd.concat([fever, fever.assign(DOSE="Any dose")])
highest = fever.groupby(["USUBJID", "DOSE"], as_index=False)["TEMP"].max()

table = (
    vaccinated.counts(
        highest,
        flags={
            "38.0 °C or higher": {"TEMP": ">=38"},
            "38.0 to 38.4 °C": {"TEMP": ">=38, <38.5"},
            "38.5 to 38.9 °C": {"TEMP": ">=38.5, <39"},
            "39.0 to 40.0 °C": {"TEMP": ">=39, <=40"},
            "Higher than 40.0 °C": {"TEMP": ">40"},
        },
        within="DOSE",
        percent_of="DOSE",
        top_rows={"Subjects with a diary": "n"},
        levels={"DOSE": ["Dose 1", "Dose 2", "Any dose"]},
        across="stats",
    )
    .stats(categories=["n (%)", "percent ci"], percent_ci="exact")
    .headings("column", names=["Dose", "Highest temperature"])
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.3.1.23", "Fever within 7 days after vaccination", "Vaccinated subjects"
)
report.save("reactions-fever.pdf", "reactions-fever.docx", "reactions-fever.rtf")
