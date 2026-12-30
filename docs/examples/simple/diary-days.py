"""The first of the two tables, dose 1, step by step."""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
doses = pd.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
diary = pd.read_csv("data/vax_diary.csv")  # one row for each reaction and day

# Only the first dose
doses = doses[doses["DOSE"] == "Dose 1"]
diary = diary[diary["DOSE"] == "Dose 1"]

# Is there an entry on all seven days?
days = diary.groupby(["USUBJID", "REACTION"])["DAY"].transform("nunique")
diary = diary.assign(ALLDAYS=days == 7)

subjects = ts.subject_data(
    adsl.merge(doses),
    id="USUBJID",
    by="TRT01A",
    levels={"TRT01A": ["Vaccine", "Placebo"]},
)
table = subjects.counts(
    diary,
    flags={
        "Day 1": {"DAY": 1},
        "Day 2": {"DAY": 2},
        "Day 3": {"DAY": 3},
        "Day 4": {"DAY": 4},
        "Day 5": {"DAY": 5},
        "Day 6": {"DAY": 6},
        "Day 7": {"DAY": 7},
        "All 7 days": {"ALLDAYS": True},
    },
    within="REACTION",
    levels={
        "REACTION": ["Pain", "Redness", "Swelling", "Fatigue", "Headache", "Fever"]
    },
)
table = table.headings("column", names=["Reaction", "Day"]).blank_lines()

report = tr.Report(table).title(
    "Table 14.3.1.28", "Diary entries after dose 1", "Vaccinated subjects"
)
report.save("diary-dose-1.pdf")
