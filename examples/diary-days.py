"""Diary cards: entries on each day

One table for each dose: for each reaction, the subjects with an entry on each day, and those with an
entry on all seven days. 100% is the subjects who got this dose. A subject has entries on several days,
and `per_subject={"DAY": "each"}` counts each of them. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
doses = pd.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
diary = pd.read_csv("data/vax_diary.csv")  # one row for each reaction and day
# Is there an entry on all seven days?
days = diary.groupby(["USUBJID", "DOSE", "REACTION"])["DAY"].transform("nunique")
diary["ALLDAYS"] = days == 7
reactions = ["Pain", "Redness", "Swelling", "Fatigue", "Headache", "Fever"]
tables = []
for number, dose in enumerate(["Dose 1", "Dose 2"], 28):
    subjects = ts.subject_data(
        adsl.merge(doses[doses["DOSE"] == dose]),
        id="USUBJID",
        by="TRT01A",
        levels={"TRT01A": ["Vaccine", "Placebo"]},
    )
    tables.append(
        subjects.table(
            diary[diary["DOSE"] == dose],
            sections="REACTION",
            per_subject={"DAY": "each"},
            levels={
                "REACTION": reactions,
                "DAY": {f"Day {day}": day for day in range(1, 8)},
            },
            labels={"REACTION": "Reaction", "DAY": "Day"},
        )
        .add_count("DAY")
        .add_count(rows="All 7 days", where={"ALLDAYS": True})
        .section_labels(own_column=True)
        .page_breaks(keep_together="REACTION")
        .title(
            f"Table 14.3.1.{number}",
            f"Diary entries after {dose.lower()}",
            "Vaccinated subjects",
        )
    )
tr.Report(tables).save(
    "diary-days.pdf", "diary-days.docx", "diary-days.rtf", "diary-days.xlsx"
)
