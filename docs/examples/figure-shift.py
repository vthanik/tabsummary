"""Figure: Baseline against the highest value

Each point is one patient. Points above the diagonal line show an increase, and points above the upper
limit of normal need a clinical review.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)

figure = safety.plot.shift(
    adlb,
    "AVAL",
    baseline={"AVISIT": "Baseline"},
    where={"PARAMCD": "ALT"},
    high="ANRHI",
    labels={"AVAL": "ALT (U/L)"},
).x_axis(scale="log")

(
    tr.Report(figure)
    .title(
        "Figure 14.3.4.1",
        "ALT: baseline against the highest value",
        "Safety population",
    )
    .save(
        "figure-shift.pdf",
        "figure-shift.docx",
        "figure-shift.rtf",
        "figure-shift.xlsx",
    )
)
