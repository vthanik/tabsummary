import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adae = pl.read_csv("data/adae.csv")
grades = {"MILD": 1, "MODERATE": 2, "SEVERE": 3}
adae = adae.with_columns(
    GRADE=pl.when(pl.col("AEOUT") == "FATAL")
    .then(5)
    .otherwise(pl.col("AESEV").replace_strict(grades, default=None))
)
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        columns=["TRT01A", "GRADE"],
        where={"TRTEMFL": "Y"},
        per_subject={"GRADE": "highest"},
        levels={
            "GRADE": {"Any grade": [1, 2, 3, 4, 5], "Grade 3-4": [3, 4], "Grade 5": 5}
        },
        labels={"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    )
    .add_count(rows="Total subjects with an event")
    .add_count("AEDECOD", inside="AEBODSYS", at_least="10%", sort=ts.FREQUENCY)
    .title("Table 14.3.1.4", "Adverse events by grade group", "Safety population")
    .save(
        "adverse-events-grade.pdf",
        "adverse-events-grade.docx",
        "adverse-events-grade.rtf",
        "adverse-events-grade.xlsx",
    )
)
