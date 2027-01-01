"""Dose proportionality

If the exposure is proportional to the dose, the logarithm of AUC or Cmax grows with a slope of 1 on the
logarithm of the dose. Each row is one linear model, added with `add_model`. The data are simulated.
"""

import numpy as np
import pandas as pd

import tabsummary as ts

pk = pd.read_csv("data/pk_dose.csv")
names = {
    "AUCT": "AUC to the last value (h*ng/mL)",
    "AUCINF": "AUC to infinity (h*ng/mL)",
    "CMAX": "Cmax (ng/mL)",
}
pk["LOGDOSE"] = np.log(pk["DOSE"])
table = ts.table(pk, id="SUBJECT")
for column, name in names.items():
    # log=True takes the logarithm of the value
    table = table.add_model(
        "linear",
        value=column,
        predictors=["LOGDOSE"],
        log=True,
        label=name,
        stats={
            "n": "n",
            "Slope": "{estimate:.2f}",
            "SE": "{se:.3f}",
            "90% CI": "90% ci",
        },
    )
table.title("Table 14.4.5", "Dose proportionality", "Pharmacokinetic population").save(
    "dose-proportionality.pdf",
    "dose-proportionality.docx",
    "dose-proportionality.rtf",
    "dose-proportionality.xlsx",
)
