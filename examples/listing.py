"""Listing of adverse events

A listing shows individual records and calculates nothing. `tr.Report` takes the data frame directly.
`sections` with `section_headings("column")` prints each patient only once, in a column at the left.
"""

import pandas as pd
import tabreport as tr

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
table = (
    adae[(adae["AESEV"] == "SEVERE") & (adae["TRTEMFL"] == "Y")]
    .merge(adsl[["USUBJID", "TRT01A"]])
    .sort_values(["USUBJID", "ASTDY"])
)
table["AEREL"] = table["AEREL"].str.capitalize()
table["AEOUT"] = table["AEOUT"].str.capitalize()
table["AENDY"] = [f"{day:.0f}" if day > 0 else "Ongoing" for day in table["AENDY"]]
(
    tr.Report(table, sections=["USUBJID", "TRT01A"])
    .section_headings("column")
    .column_headings(
        {
            "USUBJID": "Patient",
            "TRT01A": "Treatment",
            "AEDECOD": "Adverse event",
            "ASTDY": "First day",
            "AENDY": "Last day",
            "AEREL": "Related",
            "AEOUT": "Outcome",
        }
    )
    .page(width="100%")
    .page_breaks(keep_together="USUBJID")
    .title("Listing 16.2.7.1", "Severe adverse events", "Safety population")
    .save("listing.pdf", "listing.docx", "listing.rtf", "listing.xlsx")
)
