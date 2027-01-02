"""Diary cards: returned and complete

After each dose, the subjects who returned the card, and those who filled in every reaction on all seven
days. 100% is the subjects who got this dose. The last block is the percentage of the planned entries
that each subject made. It has its own data, one row for each subject. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
doses = pd.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
diary = pd.read_csv("data/vax_diary.csv")  # one row for each reaction and day
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)
planned = 6 * 7  # six reactions on seven days
entries = diary.groupby(["USUBJID", "DOSE"]).size().rename("ENTRIES").reset_index()
cards = doses.merge(entries, how="left").fillna({"ENTRIES": 0})
made = cards.groupby("USUBJID", as_index=False)["ENTRIES"].mean()
made["PERCENT"] = 100 * made["ENTRIES"] / planned
(
    vaccinated.table(
        cards,
        row_groups="DOSE",
        denominator="with_record",
        labels={"DOSE": "Dose"},
        count_stats="n/N (%)",
    )
    .add_count(
        rows={
            "Card returned": {"DIARY": "Y"},
            "All entries on all days": {"ENTRIES": planned},
        }
    )
    .add_summary(
        "PERCENT",
        label="Planned entries that were made (%)",
        data=made,
        row_groups=[],
    )
    .precision(".1f")
    .title("Table 14.3.1.27", "Completeness of the diary cards", "Vaccinated subjects")
    .save("diary.pdf", "diary.docx", "diary.rtf", "diary.xlsx")
)
