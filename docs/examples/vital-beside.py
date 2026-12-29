"""Vital signs, change beside the value

`across="values"` shows the value and the change side by side in each group. One decimal place and a smaller
font keep the six columns on one page.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = (
    safety.over_time(
        advs,
        {"AVAL": "Value", "CHG": "Change"},
        time="AVISIT",
        within="PARAM",
        across="values",
    )
    .stats("mean (sd)")
    .precision(mean=".1f", sd=".1f")
)

report = (
    tr.Report(table)
    .page(font_size=8)
    .title(
        "Table 14.3.5.2",
        "Vital signs: value and change from baseline",
        "Safety population",
    )
)
report.save("vital-beside.pdf", "vital-beside.docx", "vital-beside.rtf")
