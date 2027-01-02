"""ECG: QTc interval above the limits

QTcF is the QT interval of the ECG, corrected for heart rate. The limits for the value and for the increase
from baseline are those of the ICH E14 guideline. A subject counts if any value after baseline is above the
limit, and 100% is the subjects with a value after baseline. The data are simulated, because the values in
the public study are implausibly high.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adeg = pd.read_csv("data/adeg.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adeg,
        row_groups="PARAM",
        where={"AVISITN": ">1"},
        denominator="with_record",
        labels={"PARAM": "Test"},
        count_stats="n/N (%)",
    )
    .add_count(
        rows={
            "Longer than 450 ms": {"AVAL": ">450"},
            "Longer than 480 ms": {"AVAL": ">480"},
            "Longer than 500 ms": {"AVAL": ">500"},
            "Increase of more than 30 ms": {"CHG": ">30"},
            "Increase of more than 60 ms": {"CHG": ">60"},
        }
    )
    .add_footnote(
        "QTcF = QT interval corrected for heart rate by Fridericia's formula."
    )
    .title("Table 14.3.5.5", "QTc interval above the limits", "Safety population")
    .save("ecg.pdf", "ecg.docx", "ecg.rtf", "ecg.xlsx")
)
