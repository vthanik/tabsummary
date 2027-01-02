"""The same table, with every model written out."""

import pandas as pd

import tabsummary as ts

pk = pd.read_csv("data/pk_food.csv")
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
standard = table.add_model(
    "linear",
    value=["AUC"],
    where={"MEAL": "Standard"},
    predictors=["SUBJECT", "STATE"],
    reference={"STATE": "Fasted"},
    show=["STATE"],
    log=True,
    stats=["n", "mean (90% ci)", "estimate (90% ci)", "p-value"],
).add_model(
    "linear",
    value=["CMAX"],
    where={"MEAL": "Standard"},
    predictors=["SUBJECT", "STATE"],
    reference={"STATE": "Fasted"},
    show=["STATE"],
    log=True,
    stats=["n", "mean (90% ci)", "estimate (90% ci)", "p-value"],
)
high_fat = table.add_model(
    "linear",
    value=["AUC"],
    where={"MEAL": "High-fat"},
    predictors=["SUBJECT", "STATE"],
    reference={"STATE": "Fasted"},
    show=["STATE"],
    log=True,
    stats=["n", "mean (90% ci)", "estimate (90% ci)", "p-value"],
).add_model(
    "linear",
    value=["CMAX"],
    where={"MEAL": "High-fat"},
    predictors=["SUBJECT", "STATE"],
    reference={"STATE": "Fasted"},
    show=["STATE"],
    log=True,
    stats=["n", "mean (90% ci)", "estimate (90% ci)", "p-value"],
)
(
    ts.concat({"Standard meal": standard, "High-fat meal": high_fat})
    .title(
        "Table 14.4.6", "Effect of food on the exposure", "Pharmacokinetic population"
    )
    .save("food-effect.pdf", "food-effect.xlsx")
)
