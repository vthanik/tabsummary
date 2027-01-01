"""Figure: Adverse events of one patient

Each bar is one adverse event, from its first to its last day. An arrow means that no end date is recorded.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

figure = safety.plot.timeline(
    subject="01-718-1427",
    bars={
        "Adverse events": {
            "data": adae,
            "start": "ASTDY",
            "end": "AENDY",
            "text": "AEDECOD",
            "color": "AESEV",
        }
    },
    labels={"AESEV": "Severity"},
)

(
    tr.Report(figure)
    .title("Figure 14.3.1.6", "Adverse events of one patient")
    .save(
        "figure-timeline.pdf",
        "figure-timeline.docx",
        "figure-timeline.rtf",
        "figure-timeline.xlsx",
    )
)
