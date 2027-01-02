"""Adverse events by sex

A row group for women and a row group for men. 100% is the women or the men of each treatment, and their N
stands beside the label of the row group. `at_least` looks at each row group alone, so a term can stand in
one row group and not in the other.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        row_groups="SEX",
        where={"TRTEMFL": "Y"},
        levels={"SEX": {"Women": "F", "Men": "M"}},
        labels={"SEX": "Sex", "AEDECOD": "Preferred term"},
    )
    .add_count(rows="Any adverse event")
    .add_count("AEDECOD", at_least="15%", sort="frequency")
    .title("Table 14.3.1.10", "Adverse events by sex", "Safety population")
    .save(
        "adverse-events-sex.pdf",
        "adverse-events-sex.docx",
        "adverse-events-sex.rtf",
        "adverse-events-sex.xlsx",
    )
)
