import polars as pl

import tabsummary as ts

pk = pl.read_csv("data/pk_food.csv")
# the same model after both meals
model = {
    "value": ["AUC", "CMAX"],
    "predictors": ["SUBJECT", "STATE"],
    "classes": ["SUBJECT", "STATE"],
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
