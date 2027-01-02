import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/vax_adsl.csv")
doses = pl.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
diary = pl.read_csv("data/vax_diary.csv")  # one row for each reaction and day
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)
planned = 6 * 7  # six reactions on seven days
entries = diary.group_by("USUBJID", "DOSE").len("ENTRIES")
cards = doses.join(entries, on=["USUBJID", "DOSE"], how="left").with_columns(
    pl.col("ENTRIES").fill_null(0)
)
made = cards.group_by("USUBJID").agg(PERCENT=100 * pl.col("ENTRIES").mean() / planned)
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
