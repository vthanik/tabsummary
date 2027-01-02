"""Food effect: ratio fed to fasted

Every subject takes the drug twice, once after a meal and once without. The model has the subject and the
state (fed or fasted) as predictors of the logarithm, so the result is a ratio of geometric means. The data
are simulated.
"""

import pandas as pd

import tabsummary as ts

pk = pd.read_csv("data/pk_food.csv")
# the same model after both meals
model = {
    "value": ["AUC", "CMAX"],
    "predictors": ["SUBJECT", "STATE"],
    "reference": {"STATE": "Fasted"},
    "show": ["STATE"],
    "log": True,
    "stats": ["n", "mean (90% ci)", "estimate (90% ci)", "p-value"],
}
table = ts.table(
    pk,
    id="SUBJECT",
    labels={
        "SUBJECT": "Subject",
        "STATE": "State",
        "AUC": "AUC (h*ng/mL)",
        "CMAX": "Cmax (ng/mL)",
    },
)
(
    ts.concat(
        {
            "Standard meal": table.add_model(
                "linear", where={"MEAL": "Standard"}, **model
            ),
            "High-fat meal": table.add_model(
                "linear", where={"MEAL": "High-fat"}, **model
            ),
        }
    )
    .title(
        "Table 14.4.6", "Effect of food on the exposure", "Pharmacokinetic population"
    )
    .save("food-effect.pdf", "food-effect.docx", "food-effect.rtf", "food-effect.xlsx")
)
