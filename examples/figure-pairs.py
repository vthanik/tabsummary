"""Figure: Correlation of several measurements

Histograms of four measurements, a scatter plot of each two of them, and their correlations. In all
penguins together, longer bills are less deep. Within each species, longer bills are deeper.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

penguins = pd.read_csv("data/penguins.csv")

figure = ts.plot.pairs(
    penguins,
    {
        "bill_length": "Bill length (mm)",
        "bill_depth": "Bill depth (mm)",
        "flipper_length": "Flipper (mm)",
        "body_mass": "Body mass (g)",
    },
    by="species",
)

tr.Report(figure.theme("journal")).title(
    "Figure 3", "Measurements of 344 penguins"
).save("figure-pairs.pdf", "figure-pairs.docx", "figure-pairs.rtf", "figure-pairs.xlsx")
