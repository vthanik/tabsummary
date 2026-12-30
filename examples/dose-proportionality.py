"""Dose proportionality

If the exposure is proportional to the dose, the logarithm of AUC or Cmax grows with a slope of 1 on the
logarithm of the dose. Each row is one linear model. The data are simulated.
"""

import numpy as np
import pandas as pd
import tabreport as tr

import tabsummary as ts

pk = pd.read_csv("data/pk_dose.csv")
names = {
    "AUCT": "AUC to the last value (h*ng/mL)",
    "AUCINF": "AUC to infinity (h*ng/mL)",
    "CMAX": "Cmax (ng/mL)",
}
pk["LOGDOSE"] = np.log(pk["DOSE"])

slopes = []
for column, name in names.items():
    pk["LOGVALUE"] = np.log(pk[column])
    model = ts.model(
        pk, kind="linear", value="LOGVALUE", predictors=["LOGDOSE"], confidence=0.90
    )
    numbers = model.tables["estimates"]
    slopes.append(
        numbers[numbers["column"] == "LOGDOSE"].assign(Parameter=name, n=len(pk))
    )

table = ts.from_numbers(pd.concat(slopes), rows="Parameter").stats(
    [
        "n: {n:.0f}",
        "Slope: {estimate:.2f}",
        "SE: {std_error:.3f}",
        "90% CI: ({conf_low:.2f}, {conf_high:.2f})",
    ]
)

report = tr.Report(table).title(
    "Table 14.4.5", "Dose proportionality", "Pharmacokinetic population"
)
report.save(
    "dose-proportionality.pdf", "dose-proportionality.docx", "dose-proportionality.rtf"
)
