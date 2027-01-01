"""Adverse events by sex

A section for women and a section for men. 100% is the women or the men of each treatment, and their N
stands beside the heading of the section. `at_least` looks at each section alone, so a term can stand in
one section and not in the other.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        sections="SEX",
        where={"TRTEMFL": "Y"},
        levels={"SEX": {"Women": "F", "Men": "M"}},
        labels={"SEX": "Sex", "AEDECOD": "Preferred term"},
    )
    .add_count(label="Any adverse event")
    .add_count("AEDECOD", at_least="15%", sort="frequency")
    .title("Table 14.3.1.10", "Adverse events by sex", "Safety population")
    .save(
        "adverse-events-sex.pdf",
        "adverse-events-sex.docx",
        "adverse-events-sex.rtf",
        "adverse-events-sex.xlsx",
    )
)
