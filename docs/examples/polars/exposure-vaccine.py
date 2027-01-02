import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/vax_adsl.csv")
doses = pl.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
# 0 for a subject without a dose
number = doses.group_by("USUBJID").len("DOSES")
adsl = adsl.join(number, on="USUBJID", how="left").with_columns(
    pl.col("DOSES").fill_null(0)
)
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)
(
    vaccinated.table(total=True)
    .add_count(
        label="Number of doses",
        rows={
            "No dose": {"DOSES": "<1"},
            "Exactly 1 dose": {"DOSES": 1},
            "Exactly 2 doses": {"DOSES": 2},
            "At least 1 dose": {"DOSES": ">=1"},
        },
    )
    .add_count("DOSE", label="Dose received", data=doses)
    .title("Table 14.1.8.7", "Doses received", "All randomized subjects")
    .save(
        "exposure-vaccine.pdf",
        "exposure-vaccine.docx",
        "exposure-vaccine.rtf",
        "exposure-vaccine.xlsx",
    )
)
