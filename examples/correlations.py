"""Correlation matrix

Each cell is the correlation of two measurements, from -1 to 1. The labels are the numbers of the
rows, so column 1 is bill length. Each pair is shown once.
"""

import pandas as pd

import tabsummary as ts

penguins = pd.read_csv("data/penguins.csv")
names = {
    "bill_length": "Bill length",
    "bill_depth": "Bill depth",
    "flipper_length": "Flipper length",
    "body_mass": "Body mass",
}
(
    ts.correlations(penguins, [*names], labels=names)
    .theme("journal")
    .title("Table 7", "Correlation of body measurements in penguins")
    .save(
        "correlations.pdf",
        "correlations.docx",
        "correlations.rtf",
        "correlations.xlsx",
    )
)
