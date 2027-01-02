"""Body weight over time

The same animals are weighed repeatedly. `where` selects the days, and `row_groups` makes a block for each
day. The number of chicks decreases, because some died before day 18.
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
    .add_summary("weight", stats=["n", "mean (sd)"])
    .theme("journal")
    .title("Table 8", "Body weight of chicks by diet")
    .save("growth.pdf", "growth.docx", "growth.rtf", "growth.xlsx")
)
