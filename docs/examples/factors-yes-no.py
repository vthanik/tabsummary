"""Predictors of a low birth weight (logistic model)

Logistic regression for an outcome with two values. "Alone" has one model for each predictor, and "Together"
one model with all of them. An odds ratio of 3 for smoking means that the odds of a low birth weight are 3
times as high for smokers.
"""

import pandas as pd

import tabsummary as ts

births = pd.read_csv("data/births.csv")
births["age"] /= 5  # the odds ratio for 5 years
model = {
    "event": {"low_weight": "yes"},
    "predictors": ["age", "smokes", "race"],
    "classes": ["smokes", "race"],
    "reference": {"smokes": "no", "race": "White"},
    "stats": ["n", "events", "estimate (ci)", "p-value"],
}
(
    ts.table(
        births,
        id="mother",
        labels={"age": "Age (years), per 5", "smokes": "Smokes", "race": "Race"},
    )
    .add_part("Alone")
    .add_model("logistic", separate=True, **model)
    .add_part("Together")
    .add_model("logistic", **model)
    .title("Table 13", "Predictors of a birth weight below 2,500 g")
    .save(
        "factors-yes-no.pdf",
        "factors-yes-no.docx",
        "factors-yes-no.rtf",
        "factors-yes-no.xlsx",
    )
)
