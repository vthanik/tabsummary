"""Listing of laboratory values outside the normal range

All ALT values of the patients who became high: normal at baseline and above the normal range later. The flag H
marks the high values. To list the patients who have an abnormal value but no baseline value, as in Listing 6.1
of the PHUSE paper WP-068 on laboratory values, take `alt["BNRIND"].isna()` as the first condition of
`became_high`.
"""

import pandas as pd
import tabreport as tr

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv").merge(adsl[["USUBJID", "TRT01A"]])
alt = adlb[(adlb["PARAMCD"] == "ALT") & adlb["AVAL"].notna()]
became_high = (alt["BNRIND"] == "NORMAL") & (alt["ANRIND"] == "HIGH")
patients = alt.loc[became_high & (alt["AVISITN"] > 1), "USUBJID"]
table = alt[alt["USUBJID"].isin(patients)].sort_values(["USUBJID", "AVISITN"])
table["FLAG"] = table["ANRIND"].map({"HIGH": "H", "LOW": "L"}).fillna("")
(
    tr.Report(
        table[["USUBJID", "TRT01A", "AVISIT", "ADY", "ANRHI", "AVAL", "FLAG"]],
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
