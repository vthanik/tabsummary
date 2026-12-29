"""Vital signs with labels in separate columns

Test, visit and statistic have their own columns on the left, and each label is printed once.
`.blank_lines()` adds an empty line between the two tests.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)

table = (
    safety.over_time(
        advs,
        {"AVAL": "Value"},
        time="AVISIT",
        within="PARAM",
        where={"PARAMCD": ["SYSBP", "DIABP"]},
    )
    .stats(["n", "mean (sd)", "median", "min, max"])
    .headings("column", names=["Parameter", "Visit", "Statistic"])
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.3.5.4", "Vital signs by visit", "Safety population"
)
report.save("vital-listing.pdf", "vital-listing.docx", "vital-listing.rtf")
