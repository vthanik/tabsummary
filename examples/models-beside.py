"""Three linear models side by side

Each model adds one predictor. The cells show the mean difference in grams with its standard error in
parentheses, and stars for a small p-value. The estimated effect of smoking is larger after adjustment for
race.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

births = pd.read_csv("data/births.csv")
predictors = {"smokes": "Smokes", "race": "Race", "age": "Age (years)"}

models = {}
for count in (1, 2, 3):
    models[f"Model {count}"] = ts.model(
        births,
        kind="linear",
        value="birth_weight",
        predictors=dict(list(predictors.items())[:count]),
        levels={"smokes": ["no", "yes"], "race": ["White", "Black", "Other"]},
    ).stats("difference (se){stars}")
table = ts.combine(models, beside=True)

report = tr.Report(table).title("Table 12", "Predictors of birth weight (g)")
report.save("models-beside.pdf", "models-beside.docx", "models-beside.rtf")
