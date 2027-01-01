"""The same table, with every model written out."""

import pandas as pd

import tabsummary as ts

pk = pd.read_csv("data/pk_food.csv")
(
    ts.table(pk, id="SUBJECT", labels={"SUBJECT": "Subject"})
    .add_part("Standard meal", where={"MEAL": "Standard"})
    .add_model(
        "linear",
        value="AUC",
        label="AUC (h*ng/mL)",
        predictors=["SUBJECT", "STATE"],
        classes=["SUBJECT", "STATE"],
        reference={"STATE": "Fasted"},
        show=["STATE"],
        log=True,
        stats=["n", "mean (90% ci)", "estimate (90% ci)", "p-value"],
    )
    .add_model(
        "linear",
        value="CMAX",
        label="Cmax (ng/mL)",
        predictors=["SUBJECT", "STATE"],
        classes=["SUBJECT", "STATE"],
        reference={"STATE": "Fasted"},
        show=["STATE"],
        log=True,
        stats=["n", "mean (90% ci)", "estimate (90% ci)", "p-value"],
    )
    .add_part("High-fat meal", where={"MEAL": "High-fat"})
    .add_model(
        "linear",
        value="AUC",
        label="AUC (h*ng/mL)",
        predictors=["SUBJECT", "STATE"],
        classes=["SUBJECT", "STATE"],
        reference={"STATE": "Fasted"},
        show=["STATE"],
        log=True,
        stats=["n", "mean (90% ci)", "estimate (90% ci)", "p-value"],
    )
    .add_model(
        "linear",
        value="CMAX",
        label="Cmax (ng/mL)",
        predictors=["SUBJECT", "STATE"],
        classes=["SUBJECT", "STATE"],
        reference={"STATE": "Fasted"},
        show=["STATE"],
        log=True,
        stats=["n", "mean (90% ci)", "estimate (90% ci)", "p-value"],
    )
    .title(
        "Table 14.4.6", "Effect of food on the exposure", "Pharmacokinetic population"
    )
    .save("food-effect.pdf", "food-effect.xlsx")
)
