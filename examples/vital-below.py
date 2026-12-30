"""Vital signs, change below the value

Four statistics for the value and for the change from baseline, at each visit. `within` gives each vital
sign a block of its own.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.over_time(
    advs,
    {"AVAL": "Value", "CHG": "Change"},
    time="AVISIT",
    within="PARAM",
    levels={"AVISIT": ["Baseline", "Week 8", "Week 24"]},
).stats(["n", "mean (sd)", "median", "min, max"])

report = tr.Report(table).title(
    "Table 14.3.5.1", "Vital signs by visit", "Safety population"
)
report.save("vital-below.pdf", "vital-below.docx", "vital-below.rtf")
