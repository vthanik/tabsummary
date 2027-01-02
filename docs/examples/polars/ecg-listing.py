import polars as pl
import tabreport as tr

adsl = pl.read_csv("data/adsl.csv")
adeg = pl.read_csv("data/adeg.csv")
flags = {
    "A": pl.col("AVAL") > 450,
    "B": pl.col("AVAL") > 480,
    "C": pl.col("AVAL") > 500,
    "D": pl.col("CHG") > 30,
    "E": pl.col("CHG") > 60,
}
letters = [pl.when(passed).then(pl.lit(letter)) for letter, passed in flags.items()]
table = (
    adeg.join(adeg.filter(flags["D"]), on="USUBJID", how="semi")
    .join(adsl.select("USUBJID", "TRT01A", "AGE", "SEX"), on="USUBJID")
    .sort("TRT01A", "USUBJID", "AVISITN")
    .with_columns(
        FLAG=pl.concat_str(letters, ignore_nulls=True),
        SUBJECT=pl.format("{}, {}{}", "USUBJID", "AGE", "SEX"),
    )
)
(
    tr.Report(
        table.select("TRT01A", "SUBJECT", "AVISIT", "AVAL", "CHG", "FLAG"),
        sections=["TRT01A", "SUBJECT"],
    )
    .section_labels(own_column=True)
    .column_labels(
        {
            "TRT01A": "Treatment",
            "SUBJECT": "Subject, age, sex",
            "AVISIT": "Visit",
            "AVAL": "QTcF (ms)",
            "CHG": "Change (ms)",
            "FLAG": "Flag",
        }
    )
    .page_breaks(keep_together="SUBJECT")
    .add_footnote(
        "Flags: A, B, C = QTcF above 450, 480, 500 ms. D, E = increase above 30, 60 ms."
    )
    .title("Listing 16.2.8.2", "ECG: QTcF with flags", "Safety population")
    .save("ecg-listing.pdf", "ecg-listing.docx", "ecg-listing.rtf", "ecg-listing.xlsx")
)
