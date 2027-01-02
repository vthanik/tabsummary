"""Vital signs with labels in separate columns

Test, visit and statistic have their own columns on the left, and each label is printed once.
`layout="tabular"` does this for the tests and the visits.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        advs,
        row_groups=["PARAM", "AVISIT"],
        where={"PARAMCD": ["SYSBP", "DIABP"]},
        labels={"PARAM": "Parameter", "AVISIT": "Visit"},
        layout="tabular",
    )
    .add_summary("AVAL", stats=["n", "mean (sd)", "median", "min, max"])
    .row_labels(header="Statistic")
    .page_breaks(keep_together="AVISIT")
    .title("Table 14.3.5.4", "Vital signs by visit", "Safety population")
    .save(
        "vital-listing.pdf",
        "vital-listing.docx",
        "vital-listing.rtf",
        "vital-listing.xlsx",
    )
)
