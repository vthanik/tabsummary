"""Figure: Flow of the participants

How many were asked, how many took part, and how many stayed until the end. The counts come from the
data, and only the first two numbers are written by hand.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

liver = pd.read_csv("data/liver.csv")

figure = ts.plot.flow(
    liver,
    id="patient",
    by="treatment",
    levels={"treatment": ["Placebo", "Drug"]},
    assessed=424,
    excluded={"Did not take part": 112},
    stopped={"Got a new liver": {"outcome": "transplant"}},
)

report = tr.figure(figure).title("Figure 1", "Participants of the liver trial")
report.save(
    "figure-flow-article.pdf", "figure-flow-article.docx", "figure-flow-article.rtf"
)
