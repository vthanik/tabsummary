"""Correlation matrix

Each number says how strongly two measurements go together, from -1 to 1. `ts.stat.correlation`
calculates one pair, a loop makes all of them, and `ts.from_numbers` puts them in their place. Each
pair stands once, so the upper half stays empty.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

penguins = pd.read_csv("data/penguins.csv")
names = {
    "bill_length": "1. Bill length",
    "bill_depth": "2. Bill depth",
    "flipper_length": "3. Flipper length",
    "body_mass": "4. Body mass",
}

pairs = []
for i, row in enumerate(names):
    for j, column in enumerate(list(names)[: i + 1]):
        one = ts.stat.correlation(penguins[row], penguins[column])
        stars = (
            "" if i == j else "*" * sum(one.p_value < p for p in (0.05, 0.01, 0.001))
        )
        pairs.append((names[row], f"{j + 1}", one.estimate, stars))
numbers = pd.DataFrame(pairs, columns=["measurement", "with", "r", "stars"])

table = ts.from_numbers(numbers, rows="measurement", columns="with").stats(
    "{r:.2f}{stars}", no_value=""
)

report = (
    tr.Report(table)
    .title("Table 7", "Correlation of the size of penguins")
    .footnote(
        "Pearson correlation of 342 penguins. * p < 0.05, ** p < 0.01, *** p < 0.001."
    )
)
report.save("correlations.pdf", "correlations.docx", "correlations.rtf")
