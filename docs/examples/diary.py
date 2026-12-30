"""Diary cards: returned and complete

After each dose, the subjects who returned the card and those who filled in every reaction on all seven
days. The last block is the percentage of the planned entries that each subject made. The data are
simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
doses = pd.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
diary = pd.read_csv(
    "data/vax_diary.csv"
)  # one row for each subject, dose, reaction and day
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)

planned = 6 * 7  # six reactions on seven days
entries = diary.groupby(["USUBJID", "DOSE"]).size().rename("ENTRIES").reset_index()
cards = doses.merge(entries, how="left").fillna({"ENTRIES": 0})
made = cards.groupby("USUBJID", as_index=False)["ENTRIES"].mean()
made["PERCENT"] = 100 * made["ENTRIES"] / planned

table = ts.combine(
    {
        "": vaccinated.counts(
            cards,
            flags={
                "Card returned": {"DIARY": "Y"},
                "All entries on all days": {"ENTRIES": planned},
            },
            within="DOSE",
            percent_of="DOSE",
            top_rows={"Subjects with this dose": "n"},
        ),
        "Planned entries that were made (%)": vaccinated.summary(made, {"PERCENT": ""})
        .stats(["n", "mean (sd)", "median", "min, max"])
        .precision(mean=".1f", sd=".1f", median=".1f", min=".1f", max=".1f"),
    }
).blank_lines()

report = tr.Report(table).title(
    "Table 14.3.1.27", "Completeness of the diary cards", "Vaccinated subjects"
)
report.save("diary.pdf", "diary.docx", "diary.rtf")
