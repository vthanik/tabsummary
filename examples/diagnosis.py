"""Sensitivity and specificity

How accurately do blood values identify patients with cirrhosis, with the biopsy as reference standard?
`ts.stat.diagnostic` takes the four counts of each test, and `ts.from_numbers` creates the table.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

liver = pd.read_csv("data/liver.csv")
sick = liver["stage"] == 4
tests = {
    "Bilirubin above 1.2 mg/dL": ("bilirubin", liver["bilirubin"] > 1.2),
    "Albumin below 3.5 g/dL": ("albumin", liver["albumin"] < 3.5),
    "Platelets below 150": ("platelets", liver["platelets"] < 150),
}

rows = []
for name, (column, positive) in tests.items():
    known = liver[column].notna()
    answers = ts.stat.diagnostic(
        tp=(positive & sick & known).sum(),
        fp=(positive & ~sick & known).sum(),
        fn=(~positive & sick & known).sum(),
        tn=(~positive & ~sick & known).sum(),
    )
    for one in answers[:4]:
        percents = [100 * x for x in (one.estimate, one.conf_low, one.conf_high)]
        rows.append((name, one.measure.capitalize(), *percents))
numbers = pd.DataFrame(rows, columns=["test", "measure", "percent", "low", "high"])

table = ts.from_numbers(numbers, rows="test", columns="measure").stats(
    "{percent:.0f} ({low:.0f}, {high:.0f})"
)

report = (
    tr.Report(table)
    .title("Table 16", "Diagnostic accuracy of blood values for cirrhosis, % (95% CI)")
    .footnote("Cirrhosis = histologic stage 4. 95% CI: Wilson interval.")
)
report.save("diagnosis.pdf", "diagnosis.docx", "diagnosis.rtf")
