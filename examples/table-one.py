"""Baseline characteristics

The first table of most articles describes the participants by group. Age is roughly symmetric and is
summarized by the mean. Weight loss is skewed and is summarized by the median.

The default test matches the statistic: a t test for the mean, a rank sum test for the median, and a
chi-square test for the percentages.
"""

import pandas as pd

import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
(
    ts.table(
        lung,
        one_row_per_subject=True,
        columns="sex",
        labels={"age": "Age (years)", "weight_loss": "Weight loss (pounds)"},
    )
    .add_summary("age", stats="mean (sd)")
    .add_summary("weight_loss", stats="median (q1, q3)")
    .add_count(rows="ECOG 2 or more", where={"ecog": ">=2"})
    .add_comparison("p-value")
    .precision(sd="data+1", percent=".0%", p=".2f")
    .title("Table 1", "Baseline characteristics, by sex")
    .save("table-one.pdf", "table-one.docx", "table-one.rtf", "table-one.xlsx")
)
