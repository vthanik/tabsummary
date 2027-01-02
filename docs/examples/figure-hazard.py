"""Figure: Hazard of death over time

The hazard is the number of deaths per subject and month, among the subjects who are still alive and in
the study. It shows when the risk is highest, which a survival curve does not show at a glance.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)

figure = efficacy.plot.hazard(
    adtte,
    time="AVAL",
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
    time_unit="months",
    width=6,
).error_bars()
(
    tr.Report(figure)
    .title(
        "Figure 14.2.1.4",
        "Hazard of death in intervals of 6 months",
        "All randomized subjects",
    )
    .save(
        "figure-hazard.pdf",
        "figure-hazard.docx",
        "figure-hazard.rtf",
        "figure-hazard.xlsx",
    )
)
