"""Response in several subgroups

The response rate by sex, by stage and by ECOG score, one after the other. `ts.combine` puts the tables
into one, and each subgroup has its own N.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={
        "TRT01P": ["Chemotherapy", "New drug"],
        "SEX": {"Women": "F", "Men": "M"},
    },
)

subgroups = {"SEX": "Sex", "STAGE": "Stage", "ECOG": "ECOG score"}
table = ts.combine(
    {
        name: efficacy.summary(
            flags={"Objective response": {"BOR": ["CR", "PR"]}}, within=column
        ).stats(categories="n (%) (ci)")
        for column, name in subgroups.items()
    }
)

report = tr.Report(table).title(
    "Table 14.2.6", "Objective response by subgroup", "Full analysis set"
)
report.save(
    "response-subgroups.pdf", "response-subgroups.docx", "response-subgroups.rtf"
)
