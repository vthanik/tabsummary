"""Figure: Kaplan-Meier curves

The curves, the patients still watched, the medians and the hazard ratio in one figure. All of it comes
from the table.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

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
figure = table.compare("Chemotherapy").plot(  # New drug against Chemotherapy
    x_axis={"ticks": "every 6", "label": "Months"},
    y_axis={"label": "Alive (%)"},
)

report = tr.figure(figure).title(
    "Figure 14.2.1", "Overall survival", "Full analysis set"
)
report.save("figure-survival.pdf", "figure-survival.docx", "figure-survival.rtf")
