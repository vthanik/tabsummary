"""Figure: Correlation of two measurements

Each point is one birth, with a regression line for each group. The table below the plot gives the
correlation and the slope.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

births = pd.read_csv("data/births.csv")
births["mother_kg"] = births["mother_weight"] * 0.4536

figure = ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    by="smokes",
    fit="linear",
    levels={"smokes": {"No": "no", "Yes": "yes"}},
    labels={
        "smokes": "Smokes",
        "mother_kg": "Weight of the mother (kg)",
        "birth_weight": "Birth weight (g)",
    },
)

(
    tr.Report(figure.theme("journal"))
    .title("Figure 2", "Mother's weight and birth weight")
    .save(
        "figure-scatter.pdf",
        "figure-scatter.docx",
        "figure-scatter.rtf",
        "figure-scatter.xlsx",
    )
)
