"""A first look at new data

Leave out the list of columns, and the table shows all of them. It is a quick check before the
real work: how many values are missing, and is a number far away from the others?
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

lung = pd.read_csv("data/lung.csv").drop(columns="patient")

table = ts.summary(lung, by="sex", total="Everybody").stats(
    ["n (missing)", "median (min, max)"]
)

report = tr.Report(table).title("Table 3", "All columns of the data")
report.save("every-column.pdf", "every-column.docx", "every-column.rtf")
