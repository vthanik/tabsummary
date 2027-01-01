"""Vital signs with labels in separate columns

Test, visit and statistic have their own columns on the left, and each label is printed once.
`.section_headings("column")` does this for the tests and the visits.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        advs,
        sections=["PARAM", "AVISIT"],
        where={"PARAMCD": ["SYSBP", "DIABP"]},
        labels={"AVAL": "Value", "PARAM": "Parameter", "AVISIT": "Visit"},
    )
    .add_summary("AVAL", stats=["n", "mean (sd)", "median", "min, max"])
    .section_headings("column")
    .row_labels(heading="Statistic")
    .page_breaks(keep_together="AVISIT")
    .title("Table 14.3.5.4", "Vital signs by visit", "Safety population")
    .save(
        "vital-listing.pdf",
        "vital-listing.docx",
        "vital-listing.rtf",
        "vital-listing.xlsx",
    )
)
