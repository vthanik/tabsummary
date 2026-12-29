"""Baseline characteristics

The first table of nearly every article: who the patients are, in two groups. Age is
even enough for a mean. Weight loss has a long tail, so it gets the median.

The p-value follows the cell: a t test beside the mean, a rank test beside the median, and
chi-square beside the percent.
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
