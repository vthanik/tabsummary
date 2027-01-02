"""Vital signs, one column for each statistic

Some table shells show the statistics in columns and the treatments below each other. `stats_in_columns=True` does
this, and `row_groups` names the vital sign, the treatment and the visit.

`"ci"` belongs to the statistic before it, here the mean.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        advs,
        stats_in_columns=True,
        row_groups=["PARAM", "TRT01A", "AVISIT"],
        where={"AVISITN": ">1"},
        labels={
            "AVISIT": "Visit",
            "PARAM": "Parameter",
            "TRT01A": "Treatment",
            "CHG": "",
        },
    )
    .add_summary("CHG", stats=["n", "mean", "ci", "sd", "median", "min, max"])
    .page_breaks(keep_together="TRT01A")
    .title("Table 14.3.5.3", "Vital signs: change from baseline", "Safety population")
    .save(
        "vital-columns.pdf",
        "vital-columns.docx",
        "vital-columns.rtf",
        "vital-columns.xlsx",
    )
)
