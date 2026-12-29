"""Baseline characteristics

The first table of most articles describes the participants by group. Age is roughly symmetric and is
summarized by the mean. Weight loss is skewed and is summarized by the median.

The default test matches the statistic: a t test for the mean, a rank sum test for the median, and a
chi-square test for the percentages.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

lung = pd.read_csv("data/lung.csv")

table = (
    ts.summary(
        lung,
        {"age": "Age (years)", "weight_loss": "Weight loss (pounds)"},
        by="sex",
        flags={"ECOG 2 or more": {"ecog": ">=2"}},
    )
    .stats({"age": "mean (sd)", "weight_loss": "median (q1, q3)"})
    .precision(sd="data+1", percent=".0%", p=".2f")
    .p_values()
)

report = tr.Report(table).title("Table 1", "Baseline characteristics, by sex")
report.save("table-one.pdf", "table-one.docx", "table-one.rtf")
