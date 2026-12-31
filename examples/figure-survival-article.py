"""Figure: Survival curves of two groups

The estimated percentage of patients alive over time. The numbers below the curves are the patients at
risk. The end of a curve is based on few patients and is therefore less precise.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

lung = pd.read_csv("data/lung.csv")

table = ts.survival(
    lung,
    time={"days": "Survival"},
    event={"died": 1},
    by="sex",
    time_unit="days",
    show_in="months",
)
figure = (
    table.compare("Men")
    .plot()
    .x_axis(label="Months", ticks="every 6")
    .y_axis(label="Alive (%)")
)

report = tr.figure(figure).title("Figure 4", "Survival with advanced lung cancer")
report.save(
    "figure-survival-article.pdf",
    "figure-survival-article.docx",
    "figure-survival-article.rtf",
)
