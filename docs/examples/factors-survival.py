"""Predictors of death (Cox model)

A Cox model with four predictors. "Crude" has one model for each predictor, and "Adjusted" one model with
all of them. The hazard ratios for age and weight loss belong to an increase of 10, because the effect of
one year or one pound is small.
"""

import pandas as pd

import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
labels = {
    "age": "Age (years)",
    "sex": "Sex",
    "ecog": "ECOG score",
    "weight_loss": "Weight loss (pounds)",
}
known = lung.dropna(subset=[*labels])  # the same patients in all models
(
    ts.table(known, id="patient", labels=labels)
    .add_model(
        "cox",
        time="days",
        event={"died": 1},
        predictors=["age", "sex", "ecog", "weight_loss"],
        classes=[],  # the ECOG score is a number here
        reference={"sex": "Men"},
        per={"age": 10, "weight_loss": 10},  # for 10 years and for 10 pounds
        estimates=["crude", "adjusted"],
        stats=["estimate (ci)", "p-value"],
    )
    .add_footnote(
        f"{len(known)} of {len(lung)} patients, those without a missing value."
    )
    .theme("journal")
    .title("Table 15", "Predictors of death")
    .save(
        "factors-survival.pdf",
        "factors-survival.docx",
        "factors-survival.rtf",
        "factors-survival.xlsx",
    )
)
