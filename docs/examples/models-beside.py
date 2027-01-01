"""Three linear models in one table

Each model adds one predictor. The cells show the difference in mean birth weight in grams, with its standard
error in parentheses. The estimated effect of smoking is larger after adjustment for race.
"""

import pandas as pd

import tabsummary as ts

births = pd.read_csv("data/births.csv")
outcome = {"value": "birth_weight", "stats": "estimate (se)"}
smoking = {"classes": ["smokes"], "reference": {"smokes": "no"}}
both = {
    "classes": ["smokes", "race"],
    "reference": {"smokes": "no", "race": "White"},
}
(
    ts.table(
        births,
        id="mother",
        levels={"race": ["White", "Black", "Other"]},
        labels={"smokes": "Smokes", "race": "Race", "age": "Age (years)"},
    )
    .add_part("Model 1")
    .add_model("linear", predictors=["smokes"], **smoking, **outcome)
    .add_part("Model 2")
    .add_model("linear", predictors=["smokes", "race"], **both, **outcome)
    .add_part("Model 3")
    .add_model("linear", predictors=["smokes", "race", "age"], **both, **outcome)
    .title("Table 12", "Predictors of birth weight (g)")
    .save(
        "models-beside.pdf",
        "models-beside.docx",
        "models-beside.rtf",
        "models-beside.xlsx",
    )
)
