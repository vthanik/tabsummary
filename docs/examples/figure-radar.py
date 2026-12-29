"""Figure: Profile of common adverse events

Each spoke is a preferred term, and the distance from the center is the percent of subjects with the
event. The shape shows at a glance which events set the treatments apart.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)

figure = safety.plot.radar(
    adae, column="AEDECOD", where={"TRTEMFL": "Y"}, at_least="10%"
)

report = tr.figure(figure).title(
    "Figure 14.3.1.5",
    "Adverse events in at least 10% of the subjects of any treatment",
    "Safety population",
)
report.save("figure-radar.pdf", "figure-radar.docx", "figure-radar.rtf")
