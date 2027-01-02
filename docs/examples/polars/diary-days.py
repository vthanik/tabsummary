import polars as pl
import tabreport as tr

import tabsummary as ts

adsl = pl.read_csv("data/vax_adsl.csv")
doses = pl.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
diary = pl.read_csv("data/vax_diary.csv")  # one row for each reaction and day
# Is there an entry on all seven days?
days = pl.col("DAY").n_unique().over("USUBJID", "DOSE", "REACTION")
diary = diary.with_columns(ALLDAYS=days == 7)
reactions = ["Pain", "Redness", "Swelling", "Fatigue", "Headache", "Fever"]
tables = []
for number, dose in enumerate(["Dose 1", "Dose 2"], 28):
    subjects = ts.subject_data(
        adsl.join(doses.filter(pl.col("DOSE") == dose), on="USUBJID"),
        id="USUBJID",
        by="TRT01A",
        levels={"TRT01A": ["Vaccine", "Placebo"]},
    )
    tables.append(
        subjects.table(
            diary.filter(pl.col("DOSE") == dose),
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
