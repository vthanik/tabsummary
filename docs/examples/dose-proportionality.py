"""Dose proportionality

If the exposure is proportional to the dose, the logarithm of AUC or Cmax grows with a slope of 1 on the
logarithm of the dose. Each outcome in `value` has a linear model of its own. The data are simulated.
"""

import numpy as np
import pandas as pd

import tabsummary as ts

pk = pd.read_csv("data/pk_dose.csv")
names = {
    "AUCT": "AUC to the last value (h*ng/mL)",
    "AUCINF": "AUC to infinity (h*ng/mL)",
    "CMAX": "Cmax (ng/mL)",
    "LOGDOSE": "Logarithm of the dose",
}
pk["LOGDOSE"] = np.log(pk["DOSE"])
(
    ts.table(pk, id="SUBJECT", labels=names)
    .add_model(
        "linear",
        value=["AUCT", "AUCINF", "CMAX"],
        predictors=["LOGDOSE"],
        log=True,  # takes the logarithm of the value
        stats={
            "n": "n",
            "Slope": "{estimate:.2f}",
            "SE": "{se:.3f}",
            "90% CI": "90% ci",
        },
    )
    .title("Table 14.4.5", "Dose proportionality", "Pharmacokinetic population")
    .save(
        "dose-proportionality.pdf",
        "dose-proportionality.docx",
        "dose-proportionality.rtf",
        "dose-proportionality.xlsx",
    )
)
