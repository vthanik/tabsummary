import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
doses = pd.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
diary = pd.read_csv("data/vax_diary.csv")  # one row for each reaction and day

# Is there an entry on all seven days?
days = diary.groupby(["USUBJID", "DOSE", "REACTION"])["DAY"].transform("nunique")
diary["ALLDAYS"] = days == 7

arms = {"TRT01A": ["Vaccine", "Placebo"]}
rows = {
    "REACTION": ["Pain", "Redness", "Swelling", "Fatigue", "Headache", "Fever"],
    "DAY": {
        "Day 1": 1,
        "Day 2": 2,
        "Day 3": 3,
        "Day 4": 4,
        "Day 5": 5,
        "Day 6": 6,
        "Day 7": 7,
    },
}
labels = {"REACTION": "Reaction", "DAY": "Day"}

# The subjects who got dose 1
subjects_1 = ts.subject_data(
    adsl.merge(doses[doses["DOSE"] == "Dose 1"]),
    id="USUBJID",
    by="TRT01A",
    levels=arms,
)
# A block for each reaction, and in it a row for each day
table_1 = (
    subjects_1.table(
        diary[diary["DOSE"] == "Dose 1"],
        row_groups="REACTION",
        per_subject={"DAY": "each"},
        levels=rows,
        labels=labels,
        layout="tabular",
    )
    .add_count("DAY")
    .add_count(
        rows="All 7 days", where={"ALLDAYS": True}
    )  # the reactions in a column of their own
    .page_breaks(keep_together="REACTION")
    .title("Table 14.3.1.28", "Diary entries after dose 1", "Vaccinated subjects")
)

# The subjects who got dose 2
subjects_2 = ts.subject_data(
    adsl.merge(doses[doses["DOSE"] == "Dose 2"]),
    id="USUBJID",
    by="TRT01A",
    levels=arms,
)
# A block for each reaction, and in it a row for each day
table_2 = (
    subjects_2.table(
        diary[diary["DOSE"] == "Dose 2"],
        row_groups="REACTION",
        per_subject={"DAY": "each"},
        levels=rows,
        labels=labels,
        layout="tabular",
    )
    .add_count("DAY")
    .add_count(
        rows="All 7 days", where={"ALLDAYS": True}
    )  # the reactions in a column of their own
    .page_breaks(keep_together="REACTION")
    .title("Table 14.3.1.29", "Diary entries after dose 2", "Vaccinated subjects")
)

# Both tables in one file
tr.Report([table_1, table_2]).save(
    "diary-days.pdf", "diary-days.docx", "diary-days.rtf", "diary-days.xlsx"
)
