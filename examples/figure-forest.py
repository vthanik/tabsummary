"""Figure: Forest plot of subgroups

Each row is a subgroup. A confidence interval that includes 1 is also compatible with no treatment effect.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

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
    efficacy.table(adtte, where={"PARAMCD": "OS"}, subgroups=["SEX", "STAGE", "ECOG"])
    .add_survival(time="AVAL", time_unit="months", event={"CNSR": 0})
    .add_comparison("hazard ratio (ci)", reference="Chemotherapy")
)
figure = ts.plot.forest(table, favors=("New drug better", "Chemotherapy better"))
(
    tr.Report(figure)
    .title("Figure 14.2.2", "Overall survival by subgroup", "Full analysis set")
    .save(
        "figure-forest.pdf",
        "figure-forest.docx",
        "figure-forest.rtf",
        "figure-forest.xlsx",
    )
)
