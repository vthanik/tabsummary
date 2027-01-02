"""Figure: Flow of the participants

The numbers of participants who were screened, enrolled and followed up. The counts come from the data.
Only the first two numbers are entered by hand.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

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

tr.Report(figure.theme("journal")).title(
    "Figure 1", "Participants of the liver trial"
).save(
    "figure-flow-article.pdf",
    "figure-flow-article.docx",
    "figure-flow-article.rtf",
    "figure-flow-article.xlsx",
)
