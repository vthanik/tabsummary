"""Means of four groups on several days

Body weight of chicks on four diets, with a block for each day. The p-value of each day tests whether all diets
have the same mean. It does not say which diets differ. `ts.stat.tukey` compares them in pairs.
"""

import pandas as pd

import tabsummary as ts

chicks = pd.read_csv("data/chicks.csv")
(
    ts.table(
        chicks,
        id="chick",
        columns="diet",
        row_groups="day",
        where={"day": [0, 6, 12, 18]},
        labels={"day": "Day", "weight": "Weight (g)"},
    )
    .add_summary("weight", stats=["n", "mean ± sd"])
    .add_comparison("p-value", tests="anova")
    .theme("journal")
    .title("Table 9", "Body weight of chicks on four diets")
    .save(
        "means-by-day.pdf",
        "means-by-day.docx",
        "means-by-day.rtf",
        "means-by-day.xlsx",
    )
)
