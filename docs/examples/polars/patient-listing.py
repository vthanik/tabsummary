import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adae = pl.read_csv("data/adae.csv").sort("USUBJID", "ASTDY", maintain_order=True)
serious = adae.filter(AESER="Y")["USUBJID"]
history = pl.read_csv("data/admh.csv")
medicines = pl.read_csv("data/adcm.csv")
records = pl.concat(
    [
        history.rename({"MHDECOD": "TERM", "MHBODSYS": "CLASS"}).with_columns(
            KIND=pl.lit("Medical history")
        ),
        medicines.rename({"CMDECOD": "TERM", "CMCLAS": "CLASS"}).with_columns(
            KIND=pl.lit("Medicines")
        ),
        adae.rename({"AEDECOD": "TERM", "AEBODSYS": "CLASS"}).with_columns(
            KIND=pl.lit("Adverse events")
        ),
    ],
    how="diagonal",
)
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
(
    safety.listing(
        records.filter(pl.col("USUBJID").is_in(serious.to_list())),
        pages=["USUBJID", "TRT01A", "AGE", "SEX", "RACE"],
        row_groups="KIND",
        columns=[["TERM", "CLASS"], ["ASTDY", "AENDY"], ["AESEV", "AEOUT"]],
        levels={"KIND": ["Medical history", "Medicines", "Adverse events"]},
        labels={
            "USUBJID": "Patient",
            "TRT01A": "Treatment",
            "AGE": "Age",
            "SEX": "Sex",
            "RACE": "Race",
            "KIND": "Record",
            "TERM": "Term",
            "CLASS": "Class",
            "ASTDY": "First day",
            "AENDY": "Last day",
            "AESEV": "Severity",
            "AEOUT": "Outcome",
        },
    )
    .page(width="100%")
    .page_header(right="Page {page} of {pages}")
    .add_footnote("Day 1 is the day of the first dose.")
    .title(
        "Listing 16.2.7.4",
        "Profile of each patient with a serious adverse event",
        "Safety population",
    )
    .save(
        "patient-listing.pdf",
        "patient-listing.docx",
        "patient-listing.rtf",
        "patient-listing.xlsx",
    )
)
