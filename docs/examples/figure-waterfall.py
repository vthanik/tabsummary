"""Figure: Waterfall plot, best change in tumor size

One bar per patient. The color shows the recorded best response, not the height of the bar. The code adds
the reference lines at +20% and -30%.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    labels={"BESTCHG": "Best change in tumor size (%)", "BOR": "Best response"},
)

figure = (
    efficacy.plot.waterfall("BESTCHG", color="BOR")
    .add_refline(y=20, label="+20%")
    .add_refline(y=-30, label="-30%")
    .add_footnote(
        {
            "CR": "complete response",
            "PR": "partial response",
            "SD": "stable disease",
            "PD": "progressive disease",
        }
    )
)

(
    tr.Report(figure)
    .title(
        "Figure 14.2.3",
        "Best change from baseline in tumor size",
        "Full analysis set",
    )
    .save(
        "figure-waterfall.pdf",
        "figure-waterfall.docx",
        "figure-waterfall.rtf",
        "figure-waterfall.xlsx",
    )
)
