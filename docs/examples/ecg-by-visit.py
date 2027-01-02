"""ECG by visit: values and categories

Each visit shows the QTcF as a number and in classes. `levels` divides the values into classes for
`add_count`, and `add_summary` still uses the values themselves. In the classes, 100% is the subjects with
a value at the visit. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adeg = pd.read_csv("data/adeg.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adeg,
        row_groups="AVISIT",
        where={"AVISIT": ["Baseline", "Week 24"]},
        levels={
            "AVISIT": "AVISITN",
            "AVAL": {
                "Up to 450 ms": "<=450",
                "Above 450, up to 480 ms": ">450, <=480",
                "Above 480, up to 500 ms": ">480, <=500",
                "Above 500 ms": ">500",
            },
        },
        labels={
            "AVISIT": "Visit",
            "AVAL": "QTcF (ms)",
            "CHG": "Change (ms)",
        },
        count_stats="n/N (%)",
    )
    .add_summary("AVAL", "CHG", stats=["n", "mean (sd)", "median", "min, max"])
    .add_count("AVAL", denominator="with_value")
    .add_footnote(
        "QTcF = QT interval corrected for heart rate by Fridericia's formula."
    )
    .title("Table 14.3.5.4", "QTcF interval by visit", "Safety population")
    .save(
        "ecg-by-visit.pdf", "ecg-by-visit.docx", "ecg-by-visit.rtf", "ecg-by-visit.xlsx"
    )
)
