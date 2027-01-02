import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adexcl = pl.read_csv("data/adexcl.csv")  # one row for each subject who is left out
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# A subject who is not in adexcl is in the efficacy population
everybody = (
    adsl.select("USUBJID")
    .join(adexcl, on="USUBJID", how="left")
    .with_columns(pl.col("KIND").fill_null("In"))
)
(
    safety.table(
        everybody,
        total=True,
        levels={
            "KIND": {
                "Excluded because of withdrawal": "Withdrawal",
                "Excluded for another reason": "Other",
                "In the efficacy population": "In",
            }
        },
        labels={"KIND": "Group", "REASON": "Reason"},
    )
    .add_count("REASON", inside="KIND", sort=ts.FREQUENCY)
    .title(
        "Table 14.1.4.1",
        "From the safety population to the efficacy population",
        "Safety population",
    )
    .save(
        "populations-reasons.pdf",
        "populations-reasons.docx",
        "populations-reasons.rtf",
        "populations-reasons.xlsx",
    )
)
