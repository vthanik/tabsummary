"""Figure: Correlation of two measurements

One point for each birth, with a line for each group. The legend gives the correlation.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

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
    x_axis={"label": "Weight of the mother (kg)"},
    y_axis={"label": "Birth weight (g)"},
)

report = tr.figure(figure).title("Figure 2", "Weight of mother and child")
report.save("figure-scatter.pdf", "figure-scatter.docx", "figure-scatter.rtf")
