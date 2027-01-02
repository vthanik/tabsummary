"""Vital signs, change below the value

Four statistics for the value and for the change from baseline, at each visit. `row_groups` gives each vital sign
a block of its own, and within it one for each visit.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        advs,
        row_groups=["PARAM", "AVISIT"],
        where={"AVISIT": ["Baseline", "Week 8", "Week 24"]},
        labels={
            "AVISIT": "Visit",
            "PARAM": "Parameter",
            "AVAL": "Value",
            "CHG": "Change",
        },
    )
    .add_summary("AVAL", "CHG", stats=["n", "mean (sd)", "median", "min, max"])
    .page_breaks(keep_together="AVISIT")
    .title("Table 14.3.5.1", "Vital signs by visit", "Safety population")
    .save("vital-below.pdf", "vital-below.docx", "vital-below.rtf", "vital-below.xlsx")
)
