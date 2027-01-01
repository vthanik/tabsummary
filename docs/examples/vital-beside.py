"""Vital signs, change beside the value

With `"variables"` in `columns`, the value and the change stand side by side in each treatment. One decimal place
keeps the six columns on one page.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        advs,
        columns=["TRT01A", "variables"],
        sections=["PARAM", "AVISIT"],
        labels={
            "AVISIT": "Visit",
            "PARAM": "Parameter",
            "AVAL": "Value",
            "CHG": "Change",
        },
    )
    .add_summary("AVAL", "CHG", stats="mean (sd)")
    .precision(mean=".1f", sd=".1f")
    .row_labels(heading="Visit")
    .title(
        "Table 14.3.5.2",
        "Vital signs: value and change from baseline",
        "Safety population",
    )
    .save(
        "vital-beside.pdf", "vital-beside.docx", "vital-beside.rtf", "vital-beside.xlsx"
    )
)
