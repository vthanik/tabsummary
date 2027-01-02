import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
populations = {
    "Randomized": pl.col("RANDFL") == "Y",
    "Safety": pl.col("SAFFL") == "Y",
    "Efficacy": pl.col("EFFFL") == "Y",
    "Completed the study": pl.col("EOSSTT") == "COMPLETED",
}
members = pl.concat(
    adsl.filter(inside).with_columns(POPULATION=pl.lit(name))
    for name, inside in populations.items()
)
# crossover=True: a patient can stand in several columns
subjects = ts.subject_data(
    members,
    id="USUBJID",
    by="POPULATION",
    levels={"POPULATION": [*populations]},
    crossover=True,
)
(
    subjects.table(labels={"COUNTRY": "Country", "SITEID": "Site"})
    .add_count("SITEID", inside="COUNTRY")
    .title("Table 14.1.5", "Analysis populations by site", "All randomized patients")
    .save(
        "populations-site.pdf",
        "populations-site.docx",
        "populations-site.rtf",
        "populations-site.xlsx",
    )
)
