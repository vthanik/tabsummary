import pandas as pd
import tabreport as tr

import tabsummary as ts

pk = pd.read_csv("data/pk_food.csv")

# After the standard meal
standard_auc = ts.model(
    pk,
    kind=ts.linear(log=True),
    value="AUC",
    predictors={"SUBJECT": "Subject", "STATE": "AUC (h*ng/mL)"},
    where={"MEAL": "Standard"},
    reference={"STATE": "Fasted"},
    means="STATE",
    show="STATE",
    confidence=0.90,
)
standard_cmax = ts.model(
    pk,
    kind=ts.linear(log=True),
    value="CMAX",
    predictors={"SUBJECT": "Subject", "STATE": "Cmax (ng/mL)"},
    where={"MEAL": "Standard"},
    reference={"STATE": "Fasted"},
    means="STATE",
    show="STATE",
    confidence=0.90,
)

# After the high-fat meal
fat_auc = ts.model(
    pk,
    kind=ts.linear(log=True),
    value="AUC",
    predictors={"SUBJECT": "Subject", "STATE": "AUC (h*ng/mL)"},
    where={"MEAL": "High-fat"},
    reference={"STATE": "Fasted"},
    means="STATE",
    show="STATE",
    confidence=0.90,
)
fat_cmax = ts.model(
    pk,
    kind=ts.linear(log=True),
    value="CMAX",
    predictors={"SUBJECT": "Subject", "STATE": "Cmax (ng/mL)"},
    where={"MEAL": "High-fat"},
    reference={"STATE": "Fasted"},
    means="STATE",
    show="STATE",
    confidence=0.90,
)

table = ts.combine(
    {
        "Standard meal": ts.combine([standard_auc, standard_cmax]),
        "High-fat meal": ts.combine([fat_auc, fat_cmax]),
    }
).blank_lines()

report = tr.Report(table).title(
    "Table 14.4.6", "Effect of food on the exposure", "Pharmacokinetic population"
)
report.save("food-effect.pdf")
