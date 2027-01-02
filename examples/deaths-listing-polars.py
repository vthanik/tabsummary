import polars as pl
import tabreport as tr

adsl = pl.read_csv("data/adsl.csv")
deaths = (
    adsl.filter(pl.col("DTHFL") == "Y")
    .sort("TRT01AN", "USUBJID")
    .with_columns(DEATHDAY=pl.col("TRTDURD") + pl.col("LDDTHELD"))
)
(
    tr.Report(deaths, row_labels="USUBJID", sections="TRT01A")
    .column_labels(row_labels="Patient")
    .column_labels(
        {
            "AGE": "Age",
            "SEX": "Sex",
            "RACE": "Race",
            "TRTDURD": "Last day\nof treatment",
            "DEATHDAY": "Day of\ndeath",
            "DTHCAUS": "Cause of death",
        }
    )
    .title("Listing 16.2.7.2", "Deaths", "Safety population")
    .save(
        "deaths-listing.pdf",
        "deaths-listing.docx",
        "deaths-listing.rtf",
        "deaths-listing.xlsx",
    )
)
