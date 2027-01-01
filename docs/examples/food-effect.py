"""Food effect: ratio fed to fasted

Every subject takes the drug twice, once after a meal and once without. The model has the subject and the
state (fed or fasted) as predictors of the logarithm, so the result is a ratio of geometric means. The data
are simulated.
"""

import pandas as pd

import tabsummary as ts

pk = pd.read_csv("data/pk_food.csv")
# the same model for AUC and Cmax
model = {
    "value": ["AUC", "CMAX"],
    "predictors": ["SUBJECT", "STATE"],
    "classes": ["SUBJECT", "STATE"],
    "reference": {"STATE": "Fasted"},
    "show": ["STATE"],
    "log": True,
    "stats": ["n", "mean (90% ci)", "estimate (90% ci)", "p-value"],
}
(
    ts.table(
        pk,
        id="SUBJECT",
        labels={"SUBJECT": "Subject", "AUC": "AUC (h*ng/mL)", "CMAX": "Cmax (ng/mL)"},
    )
    .add_part("Standard meal", where={"MEAL": "Standard"})
    .add_model("linear", **model)
    .add_part("High-fat meal", where={"MEAL": "High-fat"})
    .add_model("linear", **model)
    .title(
        "Table 14.4.6", "Effect of food on the exposure", "Pharmacokinetic population"
    )
    .save("food-effect.pdf", "food-effect.docx", "food-effect.rtf", "food-effect.xlsx")
)
