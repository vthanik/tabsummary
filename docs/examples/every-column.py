"""A first look at new data

Without a list of columns, the table describes all of them. This is a quick check before the analysis for
missing values and implausible extremes.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

lung = pd.read_csv("data/lung.csv").drop(columns="patient")

table = ts.summary(lung, by="sex", total="Everybody").stats(
    ["n (missing)", "median (min, max)"]
)

report = tr.Report(table).title("Table 3", "Description of all variables")
report.save("every-column.pdf", "every-column.docx", "every-column.rtf")
