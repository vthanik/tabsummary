"""Means of three groups (mean ± SD)

The usual table of biology, food and plant science: one line for each measurement, one column for
each group. The p-value asks if all groups have the same mean. Medical journals often ask for
`"mean (sd)"` instead.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

penguins = pd.read_csv("data/penguins.csv")

table = (
    ts.summary(
        penguins,
        {
            "bill_length": "Bill length (mm)",
            "bill_depth": "Bill depth (mm)",
            "flipper_length": "Flipper length (mm)",
            "body_mass": "Body mass (g)",
        },
        by="species",
        missing=False,
    )
    .stats("mean ± sd")
    .precision(sd="data+1")
    .p_values("anova")
)

report = tr.Report(table).title("Table 4", "Size of three species of penguins")
report.save("means-groups.pdf", "means-groups.docx", "means-groups.rtf")
