"""Figure: Correlation of two measurements

Each point is one birth, with a regression line for each group. The legend gives the correlation.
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
    line=True,
    levels={"smokes": {"No": "no", "Yes": "yes"}},
    labels={"smokes": "Smokes"},
    x_axis={"label": "Mother's weight (kg)"},
    y_axis={"label": "Birth weight (g)"},
)

report = tr.figure(figure).title("Figure 2", "Mother's weight and birth weight")
report.save("figure-scatter.pdf", "figure-scatter.docx", "figure-scatter.rtf")
