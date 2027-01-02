"""Three linear models beside each other

Each model adds one predictor. The cells show the difference in mean birth weight in grams, with its standard
error in parentheses. The estimated effect of smoking is larger after adjustment for race.
"""

import pandas as pd

import tabsummary as ts

births = pd.read_csv("data/births.csv")
(
    ts.table(
        births,
        id="mother",
        levels={"race": ["White", "Black", "Other"]},
        labels={"smokes": "Smokes", "race": "Race", "age": "Age (years)"},
    )
    .add_model(
        "linear",
        value="birth_weight",
        predictors={
            "Model 1": ["smokes"],
            "Model 2": ["smokes", "race"],
            "Model 3": ["smokes", "race", "age"],
        },
        reference={"smokes": "no", "race": "White"},
        stats="estimate (se)",
    )
    .theme("journal")
    .title("Table 12", "Predictors of birth weight (g)")
    .save(
        "models-beside.pdf",
        "models-beside.docx",
        "models-beside.rtf",
        "models-beside.xlsx",
    )
)
