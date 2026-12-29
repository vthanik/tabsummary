"""Three linear models side by side

Each model has one more predictor. The number is the difference in grams, with its standard error in
brackets. The effect of smoking grows when race is held equal.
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
    ).stats("difference (se)")
table = ts.combine(models, beside=True)

report = tr.Report(table).title("Table 12", "What goes with the birth weight")
report.save("models-beside.pdf", "models-beside.docx", "models-beside.rtf")
