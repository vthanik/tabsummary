"""Overall survival by subgroup

One row per subgroup, with the hazard ratio. The p-value for interaction tests whether the treatment effect
differs between the subgroups.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"SEX": "Sex", "STAGE": "Stage", "ECOG": "ECOG score"},
)

table = (
    efficacy.survival(
        adtte,
        time={"AVAL": "Overall survival"},
        event={"CNSR": 0},
        where={"PARAMCD": "OS"},
    )
    .compare("Chemotherapy", "hazard ratio (ci)")  # New drug against Chemotherapy
    .subgroups(["SEX", "STAGE", "ECOG"], interaction=True)
)

report = tr.Report(table).title(
    "Table 14.2.3", "Overall survival by subgroup", "Full analysis set"
)
report.save("subgroups.pdf", "subgroups.docx", "subgroups.rtf")
