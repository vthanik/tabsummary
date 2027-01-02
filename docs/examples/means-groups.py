"""Means of three groups (mean ± SD)

A common layout in the life sciences: one row per measurement and one column per group. The p-value tests
whether all groups have the same mean. Many medical journals ask for `"mean (sd)"` instead.
"""

import pandas as pd

import tabsummary as ts

penguins = pd.read_csv("data/penguins.csv")
(
    ts.table(
        penguins,
        one_row_per_subject=True,
        columns="species",
        labels={
            "bill_length": "Bill length (mm)",
            "bill_depth": "Bill depth (mm)",
            "flipper_length": "Flipper length (mm)",
            "body_mass": "Body mass (g)",
        },
    )
    .add_summary(
        "bill_length", "bill_depth", "flipper_length", "body_mass", stats="mean ± sd"
    )
    .precision(sd="data+1")
    .add_comparison("p-value", tests="anova")
    .theme("journal")
    .title("Table 4", "Body measurements of three penguin species")
    .save(
        "means-groups.pdf", "means-groups.docx", "means-groups.rtf", "means-groups.xlsx"
    )
)
