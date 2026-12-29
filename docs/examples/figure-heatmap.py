"""Figure: Adverse events as a heat map

A stronger color means a higher percentage of the group. The cells show the percentages.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

figure = safety.plot.heatmap(
    adae,
    "AEBODSYS",
    where={"TRTEMFL": "Y"},
    at_least="10%",
    labels={"AEBODSYS": "System organ class"},
)

report = tr.figure(figure).title(
    "Figure 14.3.1.3",
    "Adverse events by system organ class, percentage of patients",
    "Safety population",
)
report.save("figure-heatmap.pdf", "figure-heatmap.docx", "figure-heatmap.rtf")
