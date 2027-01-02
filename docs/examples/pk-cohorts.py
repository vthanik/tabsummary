"""Pharmacokinetic parameters: groups compared with a ratio

Does the drug behave in the same way in Japanese, Chinese and European subjects? Each dose has its own block, with
a column for each group. The ratio of the geometric means has a 90% confidence interval, as usual for such
comparisons. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

pk = pd.read_csv("data/pk_dose.csv")
(
    ts.table(
        pk,
        id="SUBJECT",
        columns="COHORT",
        row_groups="DOSE",
        levels={
            "COHORT": ["European", "Japanese", "Chinese"],
            "DOSE": {f"{dose} mg": dose for dose in (25, 50, 100, 200)},
        },
        labels={
            "DOSE": "Dose",
            "AUCINF": "AUC (h*ng/mL)",
            "CMAX": "Cmax (ng/mL)",
        },
    )
    .add_summary("AUCINF", "CMAX", stats="geometric mean (90% ci)")
    .add_comparison("mean ratio (90% ci)", reference="European")
    .precision(".3g")
    .stat_labels({"geometric mean (90% ci)": "GM (90% CI)"})
    .add_footnote({"AUC": "area under the curve to infinity", "GM": "geometric mean"})
    .page(fontsize=8)
    .title(
        "Table 14.4.4",
        "Pharmacokinetic parameters by cohort",
        "Pharmacokinetic population",
    )
    .save("pk-cohorts.pdf", "pk-cohorts.docx", "pk-cohorts.rtf", "pk-cohorts.xlsx")
)
