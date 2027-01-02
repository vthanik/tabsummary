import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adscreen = pl.read_csv("data/adscreen.csv")
screened = (
    adscreen.select("USUBJID")
    .join(adsl, on="USUBJID", how="left")
    .with_columns(pl.col("TRT01A").fill_null("Not treated"))
)
columns = {
    "Not treated": "Not treated",
    "Placebo": "Placebo",
    "Low Dose": "Low Dose",
    "High Dose": "High Dose",
    "All treated": ["Placebo", "Low Dose", "High Dose"],
}
everybody = ts.subject_data(
    screened, id="USUBJID", by="TRT01A", levels={"TRT01A": columns}
)
(
    everybody.table(total=True)
    .add_count(
        rows={
            "Screened": {},
            "Randomized": {"RANDFL": "Y"},
            "Safety population": {"SAFFL": "Y"},
            "Efficacy population": {"EFFFL": "Y"},
        }
    )
    .column_labels(row_labels="Population")
    .title("Table 14.1.4.2", "Analysis populations", "All screened subjects")
    .save(
        "populations-treated.pdf",
        "populations-treated.docx",
        "populations-treated.rtf",
        "populations-treated.xlsx",
    )
)
