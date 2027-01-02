"""Listing of ECG values with a flag for each limit

Each subject has a row for each visit, with the QTcF value, its change from baseline, and letters for the limits
that are passed. To keep it short, only subjects with an increase of more than 30 ms are shown. The layout
follows the listings on pages 28 to 30 of the PHUSE paper WP-038 on studies of the QT interval. They have more
intervals, such as PR and QRS, which are more columns of the same kind. The data are simulated.
"""

import pandas as pd
import tabreport as tr

adsl = pd.read_csv("data/adsl.csv")
adeg = pd.read_csv("data/adeg.csv")
flags = {
    "A": adeg["AVAL"] > 450,
    "B": adeg["AVAL"] > 480,
    "C": adeg["AVAL"] > 500,
    "D": adeg["CHG"] > 30,
    "E": adeg["CHG"] > 60,
}
adeg["FLAG"] = ""
for letter, passed in flags.items():
    adeg["FLAG"] += passed.map({True: letter, False: ""})
table = (
    adeg[adeg["USUBJID"].isin(adeg.loc[flags["D"], "USUBJID"])]
    .merge(adsl[["USUBJID", "TRT01A", "AGE", "SEX"]])
    .sort_values(["TRT01A", "USUBJID", "AVISITN"])
)
table["SUBJECT"] = table["USUBJID"] + ", " + table["AGE"].astype(str) + table["SEX"]
(
    tr.Report(
        table[["TRT01A", "SUBJECT", "AVISIT", "AVAL", "CHG", "FLAG"]],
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
