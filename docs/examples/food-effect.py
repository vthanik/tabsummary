"""Food effect: ratio fed to fasted

Every subject takes the drug twice, once after a meal and once without. The model has the subject and the
state (fed or fasted) as predictors of the logarithm, so the result is a ratio of geometric means. The data
are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

pk = pd.read_csv("data/pk_food.csv")
names = {"AUC": "AUC (h*ng/mL)", "CMAX": "Cmax (ng/mL)"}

table = ts.combine(
    {
        f"{meal} meal": ts.combine(
            [
                ts.model(
                    pk,
                    kind=ts.linear(log=True),
                    value=column,
                    predictors={"SUBJECT": "Subject", "STATE": name},
                    where={"MEAL": meal},
                    reference={"STATE": "Fasted"},
                    means="STATE",
                    show="STATE",
                    confidence=0.90,
                )
                for column, name in names.items()
            ]
        )
        for meal in ("Standard", "High-fat")
    }
).blank_lines()

report = tr.Report(table).title(
    "Table 14.4.6", "Effect of food on the exposure", "Pharmacokinetic population"
)
report.save("food-effect.pdf", "food-effect.docx", "food-effect.rtf")
