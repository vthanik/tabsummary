"""Crossover trial: ratio of geometric means

Each subject takes both formulations of a drug, one in each period. The model uses the logarithms of the
values, with subject, period and treatment. Two formulations are usually called equivalent if the 90%
confidence interval of the ratio lies between 0.80 and 1.25. The data are simulated.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

data = pd.read_csv("data/crossover.csv")

tables = {}
for name, label in {"AUC": "AUC (h*ng/mL)", "CMAX": "Cmax (ng/mL)"}.items():
    tables[label] = ts.model(
        data,
        kind=ts.linear(log=True),
        value=name,
        predictors={
            "SUBJECT": "subject",
            "PERIOD": "period",
            "TREATMENT": "Treatment",
        },
        reference={"TREATMENT": "Reference"},
        means="TREATMENT",
        show="TREATMENT",
        confidence=0.90,
    )
table = ts.combine(tables)

report = tr.Report(table).title(
    "Table 14.4.1", "Relative bioavailability", "Pharmacokinetic population"
)
report.save("crossover.pdf", "crossover.docx", "crossover.rtf")
