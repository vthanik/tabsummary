import polars as pl

import tabsummary as ts

weights = pl.read_csv("data/anorexia.csv")
weights = weights.with_columns(change=pl.col("after") - pl.col("before"))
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
