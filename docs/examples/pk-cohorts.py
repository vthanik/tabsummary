"""Pharmacokinetic parameters: groups compared with a ratio

Does the drug behave in the same way in Japanese, Chinese and European subjects? The groups stand below each
other. The ratio of the geometric means has a 90% confidence interval, as usual for such comparisons. The
data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

pk = pd.read_csv("data/pk_dose.csv")
cohorts = ["European", "Japanese", "Chinese"]

table = (
    ts.summary(
        pk,
        {"AUCINF": "AUC to infinity (h*ng/mL)", "CMAX": "Cmax (ng/mL)"},
        by="COHORT",
        id="SUBJECT",
        within={"DOSE": "Dose"},
        levels={
            "COHORT": cohorts,
            "DOSE": {f"{dose} mg": dose for dose in (25, 50, 100, 200)},
        },
        across="stats",
        confidence=0.90,
    )
    .stats(["n", "geometric mean", "geometric mean ci"])
    .precision(".3g")
    .compare("European", "mean ratio (ci)", confidence=0.90)
    .headings("column", groups="rows", names=["Dose", "Parameter", "Cohort"])
    .show_n(False)
    .blank_lines(every=3)
)

report = tr.Report(table).title(
    "Table 14.4.4", "Pharmacokinetic parameters by cohort", "Pharmacokinetic population"
)
report.save("pk-cohorts.pdf", "pk-cohorts.docx", "pk-cohorts.rtf")
