"""One page for each laboratory test

This is known as "page by". `pages="PARAMCD"` starts a new page for each test, and `{PARAMCD}` in the title prints
the name of the test. All pages are in one document.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
tests = {
    "Alanine aminotransferase (U/L)": "ALT",
    "Bilirubin (umol/L)": "BILI",
    "Calcium (mmol/L)": "CA",
    "Creatinine (umol/L)": "CREAT",
    "Potassium (mmol/L)": "K",
}
(
    safety.table(
        adlb,
        columns=["TRT01A", "variables"],
        sections="AVISIT",
        pages="PARAMCD",
        levels={"PARAMCD": tests},
        labels={
            "AVISIT": "Visit",
            "PARAMCD": "Parameter",
            "AVAL": "Value",
            "CHG": "Change",
        },
    )
    .add_summary("AVAL", "CHG", stats=["n", "mean (sd)", "median", "min, max"])
    .title(
        "Table 14.3.4.5", "Laboratory values by visit", "Safety population", "{PARAMCD}"
    )
    .page_header(right="Page {page} of {pages}")
    .save(
        "one-page-each.pdf",
        "one-page-each.docx",
        "one-page-each.rtf",
        "one-page-each.xlsx",
    )
)
