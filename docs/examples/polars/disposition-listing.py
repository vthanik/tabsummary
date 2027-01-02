import polars as pl
import tabreport as tr

adsl = pl.read_csv("data/adsl.csv")
adds = pl.read_csv("data/adds.csv")  # one row for each patient and period
unclear = ["Withdrawal by subject", "Physician decision"]
table = (
    adds.filter(pl.col("REASON").is_in(unclear))
    .join(adsl.select("USUBJID", "TRT01A", "TRT01AN"), on="USUBJID")
    .sort("TRT01AN", "USUBJID")
    .with_columns(pl.col("SUBREAS").fill_null("Not recorded"))
)
(
    tr.Report(
        table,
        row_labels="USUBJID",
        row_groups="TRT01A",
        columns=["PERIOD", "REASON", "SUBREAS"],
    )
    .row_labels(header="Patient")
    .column_headers({"PERIOD": "Period", "REASON": "Reason", "SUBREAS": "Detail"})
    .title(
        "Listing 16.2.1.1",
        "Patients who stopped by their own or the physician's decision",
        "Safety population",
    )
    .save(
        "disposition-listing.pdf",
        "disposition-listing.docx",
        "disposition-listing.rtf",
        "disposition-listing.xlsx",
    )
)
