"""Predictors of a low birth weight (logistic model)

Logistic regression for an outcome with two values. "Crude" has one model for each predictor, and "Adjusted"
one model with all of them. An odds ratio of 3 for smoking means that the odds of a low birth weight are 3
times as high for smokers.
"""

import pandas as pd

import tabsummary as ts

births = pd.read_csv("data/births.csv")
(
    ts.table(
        births,
        id="mother",
        labels={"age": "Age (years)", "smokes": "Smokes", "race": "Race"},
    )
    .add_model(
        "logistic",
        event={"low_weight": "yes"},
        predictors=["age", "smokes", "race"],
        reference={"smokes": "no", "race": "White"},
        per={"age": 5},  # the odds ratio for 5 years
        estimates=["crude", "adjusted"],
        stats=["estimate (ci)", "p-value"],
    )
    .theme("journal")
    .title("Table 13", "Predictors of a birth weight below 2,500 g")
    .save(
        "factors-yes-no.pdf",
        "factors-yes-no.docx",
        "factors-yes-no.rtf",
        "factors-yes-no.xlsx",
    )
)
