"""Figure: Odds ratios of a model

The results of the logistic model as a figure. If a confidence interval does not include 1, the data
indicate an association between the predictor and the outcome.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

births = pd.read_csv("data/births.csv")
births["age"] /= 5  # the odds ratio for 5 years

table = ts.table(
    births,
    id="mother",
    labels={"age": "Age (years), per 5", "smokes": "Smokes", "race": "Race"},
).add_model(
    "logistic",
    event={"low_weight": "yes"},
    predictors=["age", "smokes", "race"],
    classes=["smokes", "race"],
    reference={"smokes": "no", "race": "White"},
)
figure = ts.plot.forest(table)
(
    tr.Report(figure)
    .title("Figure 3", "Predictors of a birth weight below 2,500 g")
    .save("figure-odds.pdf", "figure-odds.docx", "figure-odds.rtf", "figure-odds.xlsx")
)
