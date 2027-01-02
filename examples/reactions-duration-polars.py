import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/vax_adsl.csv")
# One row for each subject, dose, reaction and day
diary = pl.read_csv("data/vax_diary.csv")
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)
present = diary.filter(pl.col("GRADE") > 0)
days = present.group_by("USUBJID", "REACTION", "DOSE").len("DAYS")
(
    vaccinated.table(
        days,
        columns="TRT01A",
        stats_in_columns=True,
        row_groups=["REACTION", "DOSE"],
        levels={
            "REACTION": ["Pain", "Redness", "Swelling", "Fatigue", "Headache", "Fever"]
        },
        labels={"DAYS": "", "REACTION": "Reaction", "DOSE": "Dose"},
        layout="tabular",
    )
    .add_summary("DAYS", stats=["n", "mean (sd)", "median", "min, max"])
    .title(
        "Table 14.3.1.26",
        "Days with a reaction in the 7 days after vaccination",
        "Vaccinated subjects",
    )
    .save(
        "reactions-duration.pdf",
        "reactions-duration.docx",
        "reactions-duration.rtf",
        "reactions-duration.xlsx",
    )
)
