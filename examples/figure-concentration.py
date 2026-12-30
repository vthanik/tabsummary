"""Figure: Drug concentration over two days

Each subject took the drug twice, 24 hours apart. The marks are every 6 hours, and the two lines show the
doses. The distances between the points are the real times, so the early samples stand close together. The
data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

data = pd.read_csv("data/twodoses.csv")

figure = ts.plot.concentration(
    data,
    "LEVEL",
    time="HOUR",
    id="SUBJECT",
    by="FORM",
    scale="linear",
    x_axis={"ticks": "every 6", "label": "Hours after the first dose"},
    y_axis={"label": "Concentration (ng/mL), mean (SD)"},
    x_lines={0: "Dose 1", 24: "Dose 2"},
)

report = tr.figure(figure).title(
    "Figure 14.4.1", "Drug concentration over two days", "All subjects"
)
report.save(
    "figure-concentration.pdf", "figure-concentration.docx", "figure-concentration.rtf"
)
