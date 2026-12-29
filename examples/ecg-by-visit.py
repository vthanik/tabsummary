"""ECG by visit: values and categories

Each visit shows the QTcF as a value and in categories. The categories come from a second column with the
same values, which `levels` divides into intervals. The data are simulated.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adeg = pd.read_csv("data/adeg.csv")
adeg["CLASS"] = adeg["AVAL"]
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = (
    safety.over_time(
        adeg,
        {"AVAL": "QTcF (ms)", "CHG": "Change (ms)", "CLASS": "QTcF in classes"},
        time="AVISIT",
        where={"AVISIT": ["Baseline", "Week 24"]},
        levels={
            "CLASS": {
                "Up to 450 ms": "<=450",
                "Above 450, up to 480 ms": ">450, <=480",
                "Above 480, up to 500 ms": ">480, <=500",
                "Above 500 ms": ">500",
            }
        },
    )
    .stats(["n", "mean (sd)", "median", "min, max"])
    .blank_lines()
)

report = (
    tr.Report(table)
    .title("Table 14.3.5.4", "QTcF interval by visit", "Safety population")
    .footnote("QTcF = QT interval corrected for heart rate by Fridericia's formula.")
    .page(font_size=8)
)
report.save("ecg-by-visit.pdf", "ecg-by-visit.docx", "ecg-by-visit.rtf")
