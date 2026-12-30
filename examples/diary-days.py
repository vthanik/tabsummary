"""Diary cards: entries on each day

One table for each dose: for each reaction, the subjects with an entry on each day, and those with an entry
on all seven days. 100% is the subjects who got this dose. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
doses = pd.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
diary = pd.read_csv(
    "data/vax_diary.csv"
)  # one row for each subject, dose, reaction and day
days = diary.groupby(["USUBJID", "DOSE", "REACTION"])["DAY"].transform("nunique")
diary["ALLDAYS"] = days == 7

reports = []
for number, dose in enumerate(["Dose 1", "Dose 2"], 28):
    subjects = ts.subject_data(
        adsl.merge(doses[doses["DOSE"] == dose]),
        id="USUBJID",
        by="TRT01A",
        levels={"TRT01A": ["Vaccine", "Placebo"]},
    )
    table = (
        subjects.counts(
            diary[diary["DOSE"] == dose],
            flags={f"Day {day}": {"DAY": day} for day in range(1, 8)}
            | {"All 7 days": {"ALLDAYS": True}},
            within="REACTION",
            levels={
                "REACTION": [
                    "Pain",
                    "Redness",
                    "Swelling",
                    "Fatigue",
                    "Headache",
                    "Fever",
                ]
            },
        )
        .headings("column", names=["Reaction", "Day"])
        .blank_lines()
    )
    reports.append(
        tr.Report(table)
        .title(
            f"Table 14.3.1.{number}",
            f"Diary entries after {dose.lower()}",
            "Vaccinated subjects",
        )
        .page(keep_together=True)
    )
tr.save(reports, "diary-days.pdf", "diary-days.docx", "diary-days.rtf")
