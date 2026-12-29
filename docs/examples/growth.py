"""Body weight over time

The same animals are weighed repeatedly. `at` selects the days for the table. `n` decreases because some
chicks died before day 18.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

chicks = pd.read_csv("data/chicks.csv")

table = ts.over_time(
    chicks,
    {"weight": "Weight (g)"},
    time="day",
    by="diet",
    id="chick",
    at="0 to 18 by 6",
    labels={"day": "Day"},
).stats(["n", "mean (sd)"])

report = tr.Report(table).title("Table 8", "Body weight of chicks by diet")
report.save("growth.pdf", "growth.docx", "growth.rtf")
