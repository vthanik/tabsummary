"""Figure: Drug concentration over two days

Each subject took the drug twice, 24 hours apart. The marks are every 6 hours, and the two lines show the
doses. The distances between the points are the real times, so the early samples stand close together. The
data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

data = pd.read_csv("data/twodoses.csv")

figure = (
    ts.plot.concentration(data, "LEVEL", x="HOUR", id="SUBJECT", by="FORM")
    .x_axis(ticks="every 6", label="Hours after the first dose")
    .y_axis(label="Concentration (ng/mL), mean (SD)")
    .add_refline(x=0, label="Dose 1")
    .add_refline(x=24, label="Dose 2")
)

tr.Report(figure).title(
    "Figure 14.4.1", "Drug concentration over two days", "All subjects"
).save(
    "figure-concentration.pdf",
    "figure-concentration.docx",
    "figure-concentration.rtf",
    "figure-concentration.xlsx",
)
