"""Figure: Survival curves of two groups

The estimated percentage of patients alive over time. The numbers below the curves are the patients at
risk. The end of a curve is based on few patients and is therefore less precise.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

lung = pd.read_csv("data/lung.csv")

figure = (
    ts.plot.survival(
        lung,
        time="days",
        event={"died": 1},
        by="sex",
        time_unit="days",
        display_unit="months",
    )
    .add_comparison("hazard ratio (ci)", "p-value", reference="Men")
    .x_axis(label="Months", ticks="every 6")
    .y_axis(label="Alive (%)")
)
(
    tr.Report(figure.theme("journal"))
    .title("Figure 4", "Survival with advanced lung cancer")
    .save(
        "figure-survival-article.pdf",
        "figure-survival-article.docx",
        "figure-survival-article.rtf",
        "figure-survival-article.xlsx",
    )
)
