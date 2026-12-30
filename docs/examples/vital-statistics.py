"""Vital signs, statistics in columns and treatments below each other

The columns at the left name the test, the treatment with its N, and the visit. `within` lists the test
and the treatment, `across="stats"` gives each statistic its own column, and `levels` adds a block with
all patients.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
arms = ["Placebo", "Low Dose", "High Dose"]

# No by=: the treatments are rows here, not columns.
safety = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})

table = (
    safety.over_time(
        advs,
        "AVAL",
        time="AVISIT",
        within=["PARAM", "TRT01A"],
        where={"PARAMCD": ["SYSBP", "DIABP"]},
        levels={"TRT01A": {**{arm: arm for arm in arms}, "Total": arms}},
        across="stats",
    )
    .stats(["n", "mean", "sd", "median", "min", "max"])
    .headings("column", names=["Test", "Treatment", "Visit"])
    .blank_lines(after="TRT01A")
)

report = tr.Report(table).title(
    "Table 14.3.5.6", "Vital signs by treatment and visit", "Safety population"
)
report.save("vital-statistics.pdf", "vital-statistics.docx", "vital-statistics.rtf")
