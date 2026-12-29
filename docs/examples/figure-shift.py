"""Figure: Baseline against the highest value

Each point is one patient. Points above the diagonal line show an increase, and points above the upper
limit of normal need a clinical review.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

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
    start={"AVISIT": "Baseline"},
    where={"PARAMCD": "ALT"},
    high="ANRHI",
    x_axis={"label": "Baseline ALT (U/L)", "scale": "log", "min": 5, "max": 200},
    y_axis={
        "label": "Highest ALT after baseline (U/L)",
        "scale": "log",
        "min": 5,
        "max": 200,
    },
)

report = tr.figure(figure).title(
    "Figure 14.3.4.1", "ALT: baseline against the highest value", "Safety population"
)
report.save("figure-shift.pdf", "figure-shift.docx", "figure-shift.rtf")
