"""Laboratory shift from baseline

From the start to the highest value later. Read a line from left to right: of those who were normal
at the start, how many had a high value at some time?
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
table = safety.crosstab(
    adlb,
    rows={"BNRIND": "At the start"},
    columns={"ANRIND": "Highest value later"},
    within="PARAM",
    where={"PARAMCD": ["ALT", "BILI", "CREAT"], "AVISITN": ">1"},
    highest="ANRIND",
    levels={"BNRIND": order, "ANRIND": order},
)

report = tr.Report(table).title(
    "Table 14.3.4.2", "Shift from baseline to the highest value", "Safety population"
)
report.save("lab-shift.pdf", "lab-shift.docx", "lab-shift.rtf")
