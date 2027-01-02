"""Crossover trial: ratio of geometric means

Each subject takes both formulations of a drug, one in each period. The model uses the logarithms of the
values, with subject, period and treatment. Two formulations are usually called equivalent if the 90%
confidence interval of the ratio lies between 0.80 and 1.25. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

data = pd.read_csv("data/crossover.csv")
(
    ts.table(
        data,
        id="SUBJECT",
        labels={
            "SUBJECT": "subject",
            "PERIOD": "period",
            "TREATMENT": "Treatment",
            "AUC": "AUC (h*ng/mL)",
            "CMAX": "Cmax (ng/mL)",
        },
    )
    .add_model(
        "linear",
        value=["AUC", "CMAX"],
        predictors=["SUBJECT", "PERIOD", "TREATMENT"],
        classes=["PERIOD"],
        reference={"TREATMENT": "Reference"},
        show=["TREATMENT"],
        log=True,
        stats=["n", "mean (90% ci)", "estimate (90% ci)", "p-value"],
    )
    .title("Table 14.4.1", "Relative bioavailability", "Pharmacokinetic population")
    .save("crossover.pdf", "crossover.docx", "crossover.rtf", "crossover.xlsx")
)
