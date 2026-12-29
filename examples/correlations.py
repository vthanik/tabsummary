"""Correlation matrix

Each cell is the correlation of two measurements, from -1 to 1. The headings are the numbers of the
rows, so column 1 is bill length. Each pair is shown once, and the stars mark small p-values.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

penguins = pd.read_csv("data/penguins.csv")

table = ts.correlations(
    penguins,
    {
        "bill_length": "Bill length",
        "bill_depth": "Bill depth",
        "flipper_length": "Flipper length",
        "body_mass": "Body mass",
    },
    stars=True,
)

report = tr.Report(table).title(
    "Table 7", "Correlation of body measurements in penguins"
)
report.save("correlations.pdf", "correlations.docx", "correlations.rtf")
