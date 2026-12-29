"""Figure: Adverse events of one patient

Each bar is one adverse event, from its first to its last day. An arrow means that no end date is recorded.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

figure = safety.plot.timeline(
    subject="01-718-1427",
    bars={
        "Adverse events": {
            "data": adae.drop_duplicates(["USUBJID", "AEDECOD", "ASTDY"]),
            "start": "ASTDY",
            "end": "AENDY",
            "text": "AEDECOD",
            "color": "AESEV",
        }
    },
    colors={"MILD": "#cfe0f3", "MODERATE": "#f2a25c", "SEVERE": "#c8553d"},
)

report = tr.figure(figure).title("Figure 14.3.1.6", "Adverse events of one patient")
report.save("figure-timeline.pdf", "figure-timeline.docx", "figure-timeline.rtf")
