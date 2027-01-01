"""Adverse events by maximum severity

Each patient counts once for each preferred term, at the maximum severity. The three rows of the
severity therefore add up to the row of the term. `per_subject` lists the severities from the lowest to
the highest, and the last one that a patient has counts. 100% is N.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        where={"TRTEMFL": "Y"},
        per_subject={"AESEV": ["MILD", "MODERATE", "SEVERE"]},
        levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
        labels={"AEDECOD": "Preferred term", "AESEV": "Maximum severity"},
    )
    .add_count(label="Any adverse event")
    .add_count("AESEV")
    .add_count("AESEV", inside="AEDECOD", label="", at_least="12%", sort="frequency")
    .title("Table 14.3.1.4", "Adverse events by maximum severity", "Safety population")
    .save(
        "adverse-events-severity.pdf",
        "adverse-events-severity.docx",
        "adverse-events-severity.rtf",
        "adverse-events-severity.xlsx",
    )
)
