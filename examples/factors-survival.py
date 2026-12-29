"""Predictors of death (Cox model)

A Cox model with four predictors. "Alone" is a model with one predictor, "Together" holds all of
them. The effect of age is for 10 years, because one year changes little.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

lung = pd.read_csv("data/lung.csv")

table = ts.model(
    lung,
    kind="cox",
    time="days",
    event={"died": 1},
    predictors={
        "age": "Age (years)",
        "sex": "Sex",
        "ecog": "ECOG score",
        "weight_loss": "Weight loss (pounds)",
    },
    reference={"sex": "Men"},
    per={"age": 10, "weight_loss": 10},
    alone=True,
)

report = tr.Report(table).title("Table 15", "Predictors of death")
report.save("factors-survival.pdf", "factors-survival.docx", "factors-survival.rtf")
