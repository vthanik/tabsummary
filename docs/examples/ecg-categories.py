"""ECG: categories of the value and of the increase

Each visit has two blocks: the class of the QTcF value, and the class of the increase from baseline. 100% is
the subjects with a value. The last row counts all increases of more than 30 ms once more, because classes in
`levels` may overlap. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adeg = pd.read_csv("data/adeg.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adeg,
        row_groups=["PARAM", "AVISIT"],
        denominator="with_value",
        levels={
            "AVISIT": "AVISITN",
            "AVAL": {
                "450 ms or less": "<=450",
                "More than 450 to 480 ms": ">450, <=480",
                "More than 480 to 500 ms": ">480, <=500",
                "More than 500 ms": ">500",
            },
            "CHG": {
                "30 ms or less": "<=30",
                "More than 30 to 60 ms": ">30, <=60",
                "More than 60 ms": ">60",
                "Any increase of more than 30 ms": ">30",
            },
        },
        labels={
            "PARAM": "Test",
            "AVISIT": "Visit",
            "AVAL": "Value",
            "CHG": "Increase from baseline",
        },
        count_stats="n/N (%)",
        layout={"PARAM": "tabular", "AVISIT": "tabular"},
    )
    .add_count("AVAL", "CHG")
    .blank_lines(after="AVISIT")
    .page_breaks(keep_together="AVISIT")
    .add_footnote(
        "QTcF = QT interval corrected for heart rate by Fridericia's formula."
    )
    .title("Table 14.3.5.7", "Categories of the QTc interval", "Safety population")
    .save(
        "ecg-categories.pdf",
        "ecg-categories.docx",
        "ecg-categories.rtf",
        "ecg-categories.xlsx",
    )
)
