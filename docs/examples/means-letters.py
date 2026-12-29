"""Means with letters for the differences

Groups in a row that share a letter do not differ significantly in the Tukey test. On day 18, the chicks on
diet 3 are heavier than those on diet 1. Diets 2 and 4 lie between them and do not differ from either.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

chicks = pd.read_csv("data/chicks.csv")

table = (
    ts.over_time(
        chicks,
        {"weight": "Weight (g)"},
        time="day",
        by="diet",
        id="chick",
        at="0 to 18 by 6",
        labels={"day": "Day"},
    )
    .stats(["n", "mean ± sd"])
    .p_values("anova", letters="tukey")
)

report = tr.Report(table).title("Table 9", "Body weight of chicks on four diets")
report.save("means-letters.pdf", "means-letters.docx", "means-letters.rtf")
