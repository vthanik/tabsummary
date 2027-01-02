"""Listing of patients who stopped for an unclear reason

Reasons such as "Withdrawal by subject" can hide an adverse event or a lack of efficacy. This listing prints the
detail that the site recorded, so that a reader can judge it. Each treatment has its own row group. The layout
follows Listing 7.1 of the PHUSE paper on demographics, disposition and medication. The reasons are simulated.
"""

import pandas as pd
import tabreport as tr

adsl = pd.read_csv("data/adsl.csv")
adds = pd.read_csv("data/adds.csv")  # one row for each patient and period
unclear = ["Withdrawal by subject", "Physician decision"]
table = (
    adds[adds["REASON"].isin(unclear)]
    .merge(adsl[["USUBJID", "TRT01A", "TRT01AN"]], on="USUBJID")
    .sort_values(["TRT01AN", "USUBJID"])
    .fillna({"SUBREAS": "Not recorded"})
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
