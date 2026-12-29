"""Laboratory values by visit

The value and the change below each other, in a block for each test. The decimals follow the data of
each test: potassium has more than the liver test.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.over_time(
    adlb,
    {"AVAL": "Value", "CHG": "Change"},
    time="AVISIT",
    within="PARAM",
    where={"PARAMCD": ["ALT", "K"]},
).stats("mean (sd)")

report = tr.Report(table).title(
    "Table 14.3.4.1", "Laboratory values and change from baseline", "Safety population"
)
report.save("lab-by-visit.pdf", "lab-by-visit.docx", "lab-by-visit.rtf")
