"""Adverse events in one sex only

Only men can have a disorder of the prostate. `at_risk` says so for this row: its 100% is the men of
each treatment. For all other rows, 100% is N. `stats="n/N (%)"` prints both numbers.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        where={
            "TRTEMFL": "Y",
            "AEDECOD": ["Benign prostatic hyperplasia", "Pruritus", "Dizziness"],
        },
        labels={"AEDECOD": "Preferred term"},
    )
    .add_count(
        "AEDECOD",
        stats="n/N (%)",
        at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}},
        sort=ts.FREQUENCY,
    )
    .title(
        "Table 14.3.1.7",
        "Adverse events with a restricted population at risk",
        "Safety population",
    )
    .save(
        "adverse-events-men.pdf",
        "adverse-events-men.docx",
        "adverse-events-men.rtf",
        "adverse-events-men.xlsx",
    )
)
