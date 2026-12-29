"""Before and after a therapy

Each group has the weight before, the weight after, and the mean change with its interval. The
lines below compare the change with usual care, as if all had the same weight before (ANCOVA).
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

weights = pd.read_csv("data/anorexia.csv")
weights["change"] = weights["after"] - weights["before"]

table = (
    ts.summary(
        weights,
        {"before": "Before", "after": "After", "change": "Change"},
        by="therapy",
        levels={"therapy": ["Usual care", "Cognitive", "Family"]},
    )
    .stats("mean (sd)")
    .stats({"change": "mean (ci)"})
    .precision(".1f", p=".3f")
    .compare("Usual care", of=["change"], adjust=["before"], place="below")
    .p_values()
)

report = tr.Report(table).title(
    "Table 6", "Weight in pounds, before and after three therapies"
)
report.save("before-after.pdf", "before-after.docx", "before-after.rtf")
