"""Adverse events by time on treatment

The patients with an event within 4 weeks, within 12 weeks, or at any time. A longer period contains the
shorter ones, so a patient can count in several columns and the numbers increase from left to right.
`per_subject={"ASTDY": "each"}` allows this. 100% is N.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        columns=["TRT01A", "ASTDY"],
        where={"TRTEMFL": "Y"},
        per_subject={"ASTDY": "each"},
        levels={"ASTDY": {"4 weeks": "<=28", "12 weeks": "<=84", "Any time": ">=1"}},
        labels={"AEDECOD": "Preferred term"},
    )
    .add_count(label="Any adverse event")
    .add_count("AEDECOD", at_least="12%", sort="frequency")
    .title("Table 14.3.1.8", "Adverse events by time on treatment", "Safety population")
    .save(
        "adverse-events-time.pdf",
        "adverse-events-time.docx",
        "adverse-events-time.rtf",
        "adverse-events-time.xlsx",
    )
)
