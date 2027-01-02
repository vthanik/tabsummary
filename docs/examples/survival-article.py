"""Survival by sex

A standard table of a survival study: deaths, median survival, and the percentage alive at 6, 12 and 24
months. The data are in days, and `show_in` prints months. The hazard ratio and the log-rank test are shown
below.
"""

import pandas as pd

import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
(
    ts.table(lung, id="patient", columns="sex", labels={"days": "Survival (months)"})
    .add_survival(
        time="days",
        time_unit="days",
        show_in="months",
        event={"died": 1},
        at=[6, 12, 24],
    )
    .add_comparison("hazard ratio (ci)", "p-value", to="Men")
    .theme("journal")
    .title("Table 14", "Survival with advanced lung cancer")
    .save(
        "survival-article.pdf",
        "survival-article.docx",
        "survival-article.rtf",
        "survival-article.xlsx",
    )
)
