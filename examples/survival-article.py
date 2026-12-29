"""Survival by sex

The table of a survival study: deaths, the median, and how many live after 6, 12 and 24 months.
Below it stand the hazard ratio and the log-rank test.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

lung = pd.read_csv("data/lung.csv")

table = (
    ts.survival(
        lung,
        time={"days": "Survival (months)"},
        event={"died": 1},
        by="sex",
        at=[6, 12, 24],
        time_unit="days",
        show_in="months",
    )
    .compare("Men")
    .p_values()
)

report = tr.Report(table).title("Table 14", "Survival with advanced lung cancer")
report.save("survival-article.pdf", "survival-article.docx", "survival-article.rtf")
