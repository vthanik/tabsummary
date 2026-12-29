"""Figure: Flow of the participants

The numbers of participants who were screened, enrolled and followed up. The counts come from the data.
Only the first two numbers are entered by hand.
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
    stopped={"Liver transplant": {"outcome": "transplant"}},
)

report = tr.figure(figure).title("Figure 1", "Participants of the liver trial")
report.save(
    "figure-flow-article.pdf", "figure-flow-article.docx", "figure-flow-article.rtf"
)
