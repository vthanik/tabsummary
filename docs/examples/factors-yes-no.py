"""Predictors of a low birth weight (logistic model)

A logistic model: the outcome is yes or no. An odds ratio of 3 for smoking means that the odds of a
small baby are 3 times as high.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

births = pd.read_csv("data/births.csv")

table = ts.model(
    births,
    kind="logistic",
    event={"low_weight": "yes"},
    predictors={"age": "Age (years)", "smokes": "Smokes", "race": "Race"},
    reference={"smokes": "no", "race": "White"},
    per={"age": 5},
    alone=True,
)

report = tr.Report(table).title("Table 13", "Predictors of a birth weight below 2,500 g")
report.save("factors-yes-no.pdf", "factors-yes-no.docx", "factors-yes-no.rtf")
