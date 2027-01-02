import polars as pl
import tabreport as tr

adsl = pl.read_csv("data/adsl.csv")
adlb = pl.read_csv("data/adlb.csv").join(adsl.select("USUBJID", "TRT01A"), on="USUBJID")
alt = adlb.filter(pl.col("PARAMCD") == "ALT", pl.col("AVAL").is_not_null())
became_high = alt.filter(
    pl.col("BNRIND") == "NORMAL", pl.col("ANRIND") == "HIGH", pl.col("AVISITN") > 1
)
letters = {"HIGH": "H", "LOW": "L"}
table = (
    alt.join(became_high, on="USUBJID", how="semi")
    .sort("USUBJID", "AVISITN")
    .with_columns(FLAG=pl.col("ANRIND").replace_strict(letters, default=""))
)
(
    tr.Report(
        table.select("USUBJID", "TRT01A", "AVISIT", "ADY", "ANRHI", "AVAL", "FLAG"),
        sections=["USUBJID", "TRT01A"],
    )
    .section_labels(own_column=True)
    .column_labels(
        {
            "USUBJID": "Patient",
            "TRT01A": "Treatment",
            "AVISIT": "Visit",
            "ADY": "Day",
            "ANRHI": "Upper limit",
            "AVAL": "ALT (U/L)",
            "FLAG": "Flag",
        }
    )
    .page_breaks(keep_together="USUBJID")
    .add_footnote("H = above the normal range. Day 1 is the day of the first dose.")
    .title(
        "Listing 16.2.8.1",
        "ALT values of patients who became high",
        "Safety population",
    )
    .save("lab-listing.pdf", "lab-listing.docx", "lab-listing.rtf", "lab-listing.xlsx")
)
