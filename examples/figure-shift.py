"""Figure: Baseline against the highest value

One point for each patient. A point above the slanted line went up, and a point above the upper
limit of normal is a value the doctor looks at.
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
    x_axis={"label": "ALT at the start (U/L)", "scale": "log", "min": 5, "max": 200},
    y_axis={"label": "Highest ALT later (U/L)", "scale": "log", "min": 5, "max": 200},
)

report = tr.figure(figure).title(
    "Figure 14.3.4.1", "ALT: baseline against the highest value", "Safety population"
)
report.save("figure-shift.pdf", "figure-shift.docx", "figure-shift.rtf")
