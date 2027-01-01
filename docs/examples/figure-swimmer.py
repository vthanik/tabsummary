"""Figure: Swimmer plot, time on treatment

One bar per patient, the longest first. Each type of event has its own symbol, and the legend gives the
number of patients.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adrs = pd.read_csv("data/cancer_adrs.csv")
efficacy = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"ITTFL": "Y"})

figure = efficacy.plot.swimmer(
    "TRTDURM",
    where={"TRT01P": "New drug", "STAGE": "III"},
    color="BOR",
    marks={"Response": {"data": adrs, "day": "STARTM"}, "Death": "DTHMONTH"},
    ongoing={"EOTSTT": "ONGOING"},
    time_unit="months",
    labels={"USUBJID": "Patient", "TRTDURM": "Months", "BOR": "Best response"},
    per_page=30,
).add_footnote(
    {
        "CR": "complete response",
        "PR": "partial response",
        "SD": "stable disease",
        "PD": "progressive disease",
        "NE": "not evaluable",
    }
)

(
    tr.Report(figure)
    .page(orientation="portrait")
    .title(
        "Figure 14.2.4",
        "Time on treatment, new drug, stage III",
        "Full analysis set",
    )
    .save(
        "figure-swimmer.pdf",
        "figure-swimmer.docx",
        "figure-swimmer.rtf",
        "figure-swimmer.xlsx",
    )
)
