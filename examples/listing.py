"""Listing of adverse events

A listing shows individual records without any counts. `tr.Report` takes the data frame directly, and
`.groups()` prints each patient identifier only once.
"""

import pandas as pd
import tabular_report as tr

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")

table = (
    adae[(adae["AESEV"] == "SEVERE") & (adae["TRTEMFL"] == "Y")]
    .merge(adsl[["USUBJID", "TRT01A"]])
    .sort_values(["USUBJID", "ASTDY"])
    .assign(
        AEREL=lambda data: data["AEREL"].str.capitalize(),
        AEOUT=lambda data: data["AEOUT"].str.capitalize(),
    )
)

report = (
    tr.Report(
        table,
        columns={
            "USUBJID": "Patient",
            "TRT01A": "Treatment",
            "AEDECOD": "Adverse event",
            "ASTDY": "First\nday",
            "AENDY": "Last\nday",
            "AEREL": "Related",
            "AEOUT": "Outcome",
        },
    )
    .title("Listing 16.2.7.1", "Severe adverse events", "Safety population")
    .footnote("Day 1 is the day of the first dose.")
    .groups("USUBJID", "TRT01A", display="column")
    .style(columns=["ASTDY", "AENDY"], align="right")
    .style(columns="AENDY", format=".0f", missing="Ongoing")
    .page(font_size=9, full_width=True, keep_together="USUBJID")
)
report.save("listing.pdf", "listing.docx", "listing.rtf")
