import polars as pl

import tabsummary as ts

adscreen = pl.read_csv("data/adscreen.csv")
randomized = pl.col("RANDDT").is_not_null()
adscreen = adscreen.with_columns(
    RANDFL=pl.when(randomized).then(pl.lit("Y")).otherwise(pl.lit("N"))
)
(
    ts.table(
        adscreen,
        id="USUBJID",
        levels={
            "RANDFL": {"Not randomized": "N", "Randomized": "Y"},
            "EOSSTT": {
                "Completed the study": "COMPLETED",
                "Discontinued": "DISCONTINUED",
            },
        },
        labels={"RANDFL": "Status", "EOSSTT": "End of study", "DCSREAS": "Reason"},
    )
    .add_count("DCSREAS", inside=["RANDFL", "EOSSTT"], sort="frequency")
    .column_headers({"All subjects": "Screened"})
    .title("Table 14.1.1", "Screening and randomization", "All screened patients")
    .save("screening.pdf", "screening.docx", "screening.rtf", "screening.xlsx")
)
