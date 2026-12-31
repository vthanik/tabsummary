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

table = efficacy.survival(
    adtte,
    time={"AVAL": "Overall survival"},
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
)
# New drug against Chemotherapy
effects = table.compare("Chemotherapy", "hazard ratio (ci)").subgroups(
    ["SEX", "STAGE", "ECOG"]
)
figure = effects.plot(favors=("New drug better", "Chemotherapy better"))

report = tr.figure(figure).title(
    "Figure 14.2.2", "Overall survival by subgroup", "Full analysis set"
)
report.save("figure-forest.pdf", "figure-forest.docx", "figure-forest.rtf")
