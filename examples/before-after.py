"""Before and after therapy

Each group has the mean weight before and after therapy, and the mean change with its 95% confidence
interval. The weight after therapy and the change are compared with usual care, adjusted for the weight
before therapy (ANCOVA). With this adjustment both give the same difference.
"""

import pandas as pd

import tabsummary as ts

weights = pd.read_csv("data/anorexia.csv")
weights["change"] = weights["after"] - weights["before"]
(
    ts.table(
        weights,
        id="patient",
        columns="therapy",
        levels={"therapy": ["Usual care", "Cognitive", "Family"]},
        labels={"before": "Before", "after": "After", "change": "Change"},
    )
    .add_summary("before", "after", stats="mean (sd)")
    .add_summary("change", stats="mean (ci)")
    .add_comparison(
        "adjusted mean (se)",
        "difference (ci)",
        "p-value",
        reference="Usual care",
        covariates=["before"],
    )
    .precision(".1f", p=".3f")
    .page(fontsize=8)
    .theme("journal")
    .title("Table 6", "Weight (pounds) before and after therapy")
    .save(
        "before-after.pdf", "before-after.docx", "before-after.rtf", "before-after.xlsx"
    )
)
