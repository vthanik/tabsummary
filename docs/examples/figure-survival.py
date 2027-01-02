"""Figure: Kaplan-Meier curves

The survival curves with the numbers at risk, the medians, the hazard ratio and the log-rank test. The results
are the same as in a table with `.add_survival()`.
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

figure = (
    efficacy.plot.survival(
        adtte,
        time="AVAL",
        time_unit="months",
        event={"CNSR": 0},
        where={"PARAMCD": "OS"},
    )
    .add_comparison("hazard ratio (ci)", "p-value", reference="Chemotherapy")
    .x_axis(label="Months", ticks="every 6")
    .y_axis(label="Alive (%)")
)
(
    tr.Report(figure)
    .title("Figure 14.2.1", "Overall survival", "Full analysis set")
    .save(
        "figure-survival.pdf",
        "figure-survival.docx",
        "figure-survival.rtf",
        "figure-survival.xlsx",
    )
)
