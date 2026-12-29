"""Figure: Patient flow (CONSORT)

Every report of a randomized trial starts with this figure. The counts come from the data, and must
add up: if they do not, an error says where they differ.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")

figure = ts.plot.flow(
    adsl,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
    assessed=306,
    excluded={"Did not pass the screening": 52},
    received={"SAFFL": "Y"},
    stopped="DCSREAS",
    analyzed={"SAFFL": "Y"},
)

report = tr.figure(figure).title("Figure 14.1.1", "Patient flow")
report.save("figure-flow.pdf", "figure-flow.docx", "figure-flow.rtf")
