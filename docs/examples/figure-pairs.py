"""Figure: Correlation of several measurements

One scatter plot for each pair of measurements, with the correlation of all points above it. In all
penguins a longer bill is less deep. Within each species it is deeper.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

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

report = tr.figure(figure).title("Figure 3", "Measurements of 344 penguins")
report.save("figure-pairs.pdf", "figure-pairs.docx", "figure-pairs.rtf")
