"""Figure: Odds ratios of a model

The results of the logistic model as a figure. If a confidence interval does not include 1, the data
indicate an association between the predictor and the outcome.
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
    labels={"low_weight": "birth weight below 2,500 g"},
)
figure = table.plot()

report = tr.figure(figure).title(
    "Figure 3", "Predictors of a birth weight below 2,500 g"
)
report.save("figure-odds.pdf", "figure-odds.docx", "figure-odds.rtf")
