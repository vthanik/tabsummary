"""Figure: Vital signs, mean change by visit

The mean change from baseline with its 95% confidence interval. The numbers below the axis are the
patients with a value at each visit.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

figure = safety.plot.means(
    advs,
    "CHG",
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
    x_axis={"label": "Visit"},
    y_axis={"label": "Change in blood pressure (mmHg)"},
)

report = tr.figure(figure).title(
    "Figure 14.3.5.1",
    "Systolic blood pressure: mean change from baseline",
    "Safety population",
)
report.save("figure-means.pdf", "figure-means.docx", "figure-means.rtf")
