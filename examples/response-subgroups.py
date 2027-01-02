"""Response in several subgroups

The response rate of all patients, and then by sex, by stage and by ECOG score. `subgroups` names the variables.
Each subgroup has its own N, which is 100% in its row.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
efficacy = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"ITTFL": "Y"})
(
    efficacy.table(
        subgroups=["SEX", "STAGE", "ECOG"],
        levels={"SEX": {"Women": "F", "Men": "M"}},
        labels={"SEX": "Sex", "STAGE": "Stage", "ECOG": "ECOG score"},
    )
    .add_count(
        rows="Objective response", where={"BOR": ["CR", "PR"]}, stats="n (%) (ci)"
    )
    .title("Table 14.2.6", "Objective response by subgroup", "Full analysis set")
    .save(
        "response-subgroups.pdf",
        "response-subgroups.docx",
        "response-subgroups.rtf",
        "response-subgroups.xlsx",
    )
)
