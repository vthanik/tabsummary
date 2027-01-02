"""Laboratory values by visit

The value and its change from baseline, with a row group for each test and each visit. The number of decimal
places follows the data of each test, so calcium has more than ALT. `keep_together` keeps a test on one page.
To print the change in a column of its own, write `variables_in_columns=True`:
[Change beside the value](lab-change-beside.md).
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adlb,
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
        "Table 14.3.4.1",
        "Laboratory values and change from baseline",
        "Safety population",
    )
    .save(
        "lab-by-visit.pdf", "lab-by-visit.docx", "lab-by-visit.rtf", "lab-by-visit.xlsx"
    )
)
