"""Figure: Kaplan-Meier curves

The survival curves with the numbers at risk, the medians and the hazard ratio. All results come from the
table.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)

table = efficacy.survival(
    adtte,
    time={"AVAL": "Overall survival"},
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
)
figure = (
    table.compare("Chemotherapy")  # New drug against Chemotherapy
    .plot()
    .x_axis(label="Months", ticks="every 6")
    .y_axis(label="Alive (%)")
)

report = tr.figure(figure).title(
    "Figure 14.2.1", "Overall survival", "Full analysis set"
)
report.save("figure-survival.pdf", "figure-survival.docx", "figure-survival.rtf")
