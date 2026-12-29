"""Before and after therapy

Each group has the weight before, the weight after, and the mean change with its confidence interval. The
rows below compare the change with usual care, adjusted for the weight before therapy (ANCOVA).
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

report = tr.Report(table).title("Table 6", "Weight (pounds) before and after therapy")
report.save("before-after.pdf", "before-after.docx", "before-after.rtf")
