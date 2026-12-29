"""Vital signs, one column for each statistic

Some table shells show the statistics in columns and the groups below each other. `within` names the
treatment, and `across="stats"` moves the statistics into columns.

`"ci"` belongs to the statistic before it, here the mean.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv").merge(adsl[["USUBJID", "TRT01A"]])

table = ts.over_time(
    advs,
    {"CHG": "Change"},
    time="AVISIT",
    id="USUBJID",
    within="TRT01A",
    where={"PARAMCD": "SYSBP"},
    levels={
        "TRT01A": ["Placebo", "Low Dose", "High Dose"],
        "AVISIT": ["Week 8", "Week 16", "Week 24"],
    },
    across="stats",
).stats(["n", "mean", "ci", "sd", "median", "min, max"])

report = tr.Report(table).title(
    "Table 14.3.5.3",
    "Systolic blood pressure (mmHg): change from baseline",
    "Safety population",
)
report.save("vital-columns.pdf", "vital-columns.docx", "vital-columns.rtf")
