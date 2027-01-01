"""Predictors of death (Cox model)

A Cox model with four predictors. "Alone" has one model for each predictor, and "Together" one model with
all of them. The hazard ratios for age and weight loss belong to an increase of 10, because the effect of
one year or one pound is small.
"""

import pandas as pd

import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
lung["age"] /= 10  # the hazard ratio for 10 years
lung["weight_loss"] /= 10  # and for 10 pounds
labels = {
    "age": "Age (years), per 10",
    "sex": "Sex",
    "ecog": "ECOG score",
    "weight_loss": "Weight loss (pounds), per 10",
}
known = lung.dropna(subset=[*labels])  # the same patients in all models
model = {
    "time": "days",
    "event": {"died": 1},
    "predictors": [*labels],
    "classes": ["sex"],  # the ECOG score is a number here, not a class
    "reference": {"sex": "Men"},
    "stats": ["n", "events", "estimate (ci)", "p-value"],
}
(
    ts.table(known, id="patient", labels=labels)
    .add_part("Alone")
    .add_model("cox", separate=True, **model)
    .add_part("Together")
    .add_model("cox", **model)
    .add_footnote(
        f"{len(known)} of {len(lung)} patients, those without a missing value."
    )
    .title("Table 15", "Predictors of death")
    .save(
        "factors-survival.pdf",
        "factors-survival.docx",
        "factors-survival.rtf",
        "factors-survival.xlsx",
    )
)
