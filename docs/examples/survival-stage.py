"""Progression-free survival by stage, one page each

`pages="STAGE"` starts a page for each stage. N in the column headers is the number of patients with this stage,
and it is 100%. The line above the table names the stage.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"ITTFL": "Y"})
(
    efficacy.table(
        adtte,
        where={"PARAMCD": "PFS"},
        pages="STAGE",
        labels={"AVAL": "Progression-free survival (months)", "STAGE": "Stage"},
    )
    .add_survival(time="AVAL", time_unit="months", event={"CNSR": 0}, times=[6, 9, 12])
    .page_header(right="Page {page} of {pages}")
    .title("Table 14.2.5", "Progression-free survival by stage", "Full analysis set")
    .save(
        "survival-stage.pdf",
        "survival-stage.docx",
        "survival-stage.rtf",
        "survival-stage.xlsx",
    )
)
