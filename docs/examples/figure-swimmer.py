"""Figure: Swimmer plot, time on treatment

One bar per patient, the longest first. Each type of event has its own symbol, and the legend gives the
number of patients.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adrs = pd.read_csv("data/cancer_adrs.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)

figure = efficacy.plot.swimmer(
    bars="TRTDURM",
    where={"TRT01P": "New drug", "STAGE": "III"},
    color="BOR",
    levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]},
    labels={"BOR": "Best response"},
    left_columns={"USUBJID": "Patient"},
    per_page=30,
    marks={
        "Response": {"data": adrs, "day": "STARTM", "symbol": "triangle"},
        "Death": {"day": "DTHMONTH", "symbol": "square", "color": "black"},
        "Treatment ongoing": {"where": {"EOTSTT": "ONGOING"}, "symbol": "arrow"},
    },
    x_axis={"label": "Months"},
)

report = tr.figure(figure).title(
    "Figure 14.2.4",
    "Time on treatment, new drug, stage III",
    "Full analysis set",
)
report.save("figure-swimmer.pdf", "figure-swimmer.docx", "figure-swimmer.rtf")
