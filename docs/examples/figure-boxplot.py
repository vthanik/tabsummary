"""Figure: Systolic blood pressure at each visit, as box plots

The box holds the middle half of the values, and the line in it is the median. The whiskers end at the last
value within 1.5 times the height of the box, and circles are the values beyond. The mean and the number of
patients stand below the axis.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)

figure = safety.plot.boxplot(
    advs,
    "AVAL",
    x="AVISIT",
    where={"PARAMCD": "SYSBP"},
    levels={"AVISIT": "AVISITN"},
    labels={"AVISIT": "Visit", "AVAL": "Systolic blood pressure (mmHg)"},
).axis_table("mean", "n")

(
    tr.Report(figure)
    .title("Figure 14.3.5.2", "Systolic blood pressure by visit", "Safety population")
    .save(
        "figure-boxplot.pdf",
        "figure-boxplot.docx",
        "figure-boxplot.rtf",
        "figure-boxplot.xlsx",
    )
)
