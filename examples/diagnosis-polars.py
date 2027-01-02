import polars as pl

import tabsummary as ts

liver = pl.read_csv("data/liver.csv")
sick = liver["stage"] == 4
tests = {
    "Bilirubin above 1.2 mg/dL": ("bilirubin", liver["bilirubin"] > 1.2),
    "Albumin below 3.5 g/dL": ("albumin", liver["albumin"] < 3.5),
    "Platelets below 150": ("platelets", liver["platelets"] < 150),
}
rows = []
for name, (column, positive) in tests.items():
    known = liver[column].is_not_null()
    answers = ts.stat.diagnostic(
        tp=(positive & sick & known).sum(),
        fp=(positive & ~sick & known).sum(),
        fn=(~positive & sick & known).sum(),
        tn=(~positive & ~sick & known).sum(),
    )
    for one in answers[:4]:
        percents = [100 * x for x in (one.estimate, one.conf_low, one.conf_high)]
        rows.append((name, one.measure.capitalize(), *percents))
numbers = pl.DataFrame(
    rows, schema=["test", "measure", "percent", "low", "high"], orient="row"
)
(
    ts.table()
    .add_numbers(
        numbers,
        rows="test",
        columns="measure",
        stats="{percent:.0f} ({low:.0f}, {high:.0f})",
    )
    .add_footnote("Cirrhosis = histologic stage 4. 95% CI: Wilson interval.")
    .theme("journal")
    .title("Table 16", "Diagnostic accuracy of blood values for cirrhosis, % (95% CI)")
    .save("diagnosis.pdf", "diagnosis.docx", "diagnosis.rtf", "diagnosis.xlsx")
)
