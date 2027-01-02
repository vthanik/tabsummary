"""Laboratory values by visit, change beside the value

With `variables_in_columns=True`, the value and its change from baseline stand side by side below each treatment,
and each visit is one row. [By visit](lab-by-visit.md) prints the same numbers with the change below the value.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adlb,
        columns="TRT01A",
        variables_in_columns=True,
        row_groups=["PARAM", "AVISIT"],
        levels={"AVISIT": "AVISITN"},
        labels={
            "AVISIT": "Visit",
            "PARAM": "Parameter",
            "AVAL": "Value",
            "CHG": "Change",
        },
    )
    .add_summary("AVAL", "CHG", stats="mean (sd)")
    .page_breaks(keep_together="PARAM")
    .title(
        "Table 14.3.4.15",
        "Laboratory values and change from baseline",
        "Safety population",
    )
    .save(
        "lab-change-beside.pdf",
        "lab-change-beside.docx",
        "lab-change-beside.rtf",
        "lab-change-beside.xlsx",
    )
)
