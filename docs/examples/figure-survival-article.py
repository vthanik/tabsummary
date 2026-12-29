"""Figure: Survival curves of two groups

The share of patients still alive at each time. Below the curves stand the patients who are still
watched, because the end of a curve rests on few people.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

lung = pd.read_csv("data/lung.csv")

table = ts.survival(
    lung,
    time={"days": "Survival"},
    event={"died": 1},
    by="sex",
    time_unit="days",
    show_in="months",
)
figure = table.compare("Men").plot(
    x_axis={"ticks": "every 6", "label": "Months"}, y_axis={"label": "Alive (%)"}
)

report = tr.figure(figure).title("Figure 4", "Survival with advanced lung cancer")
report.save(
    "figure-survival-article.pdf",
    "figure-survival-article.docx",
    "figure-survival-article.rtf",
)
