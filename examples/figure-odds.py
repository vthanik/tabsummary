"""Figure: Odds ratios of a model

The results of the logistic model as a figure. If a confidence interval does not include 1, the data
indicate an association between the predictor and the outcome.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

births = pd.read_csv("data/births.csv")

table = ts.table(
    births,
    id="mother",
    labels={"age": "Age (years)", "smokes": "Smokes", "race": "Race"},
).add_model(
    "logistic",
    event={"low_weight": "yes"},
    predictors=["age", "smokes", "race"],
    reference={"smokes": "no", "race": "White"},
    per={"age": 5},  # the odds ratio for 5 years
)
figure = ts.plot.forest(table)
(
    tr.Report(figure.theme("journal"))
    .title("Figure 3", "Predictors of a birth weight below 2,500 g")
    .save("figure-odds.pdf", "figure-odds.docx", "figure-odds.rtf", "figure-odds.xlsx")
)
