"""Listing of deaths

One row for each patient who died: age, sex, race, the last day of treatment, the day of death and the cause. The
treatment stands above its patients. Day 1 is the first day of treatment. The layout follows Listing 11.1 of the
PHUSE paper on adverse events, and Table 9 of the FDA guide has nearly the same columns. If your data have the
words of the investigator, add them as a last column.
"""

import pandas as pd
import tabreport as tr

adsl = pd.read_csv("data/adsl.csv")
deaths = adsl[adsl["DTHFL"] == "Y"].sort_values(["TRT01AN", "USUBJID"]).copy()
deaths["DEATHDAY"] = deaths["TRTDURD"] + deaths["LDDTHELD"]
(
    tr.Report(
        deaths,
        row_labels="USUBJID",
        row_groups="TRT01A",
        columns=["AGE", "SEX", "RACE", "TRTDURD", "DEATHDAY", "DTHCAUS"],
    )
    .row_labels(header="Patient")
    .column_headers(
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
