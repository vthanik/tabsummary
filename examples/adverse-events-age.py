"""Adverse events by age group

Each row is one kind of adverse event. `columns` names the treatment and the age group, so the age
groups stand side by side below each treatment. 100% is the number of subjects in the age group, the N
above the column. An event with a missing relationship counts as related: that is the `None` in the
program.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        columns=["TRT01A", "AGEGR1"],
        where={"TRTEMFL": "Y"},
        levels={"AGEGR1": {"18 to 64": "18-64", "65 or older": ">64"}},
    )
    .add_count(
        rows={
            "Any adverse event": {},
            "Related to study drug": {"AEREL": ["PROBABLE", "POSSIBLE", None]},
            "Severe": {"AESEV": "SEVERE"},
            "Serious": {"AESER": "Y"},
            "Fatal": {"AEOUT": "FATAL"},
        }
    )
    .title("Table 14.3.1.9", "Adverse events by age group", "Safety population")
    .save(
        "adverse-events-age.pdf",
        "adverse-events-age.docx",
        "adverse-events-age.rtf",
        "adverse-events-age.xlsx",
    )
)
