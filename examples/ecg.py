"""ECG: QTc interval above the limits

QTcF is a time in the heartbeat, corrected for the heart rate. Regulators ask for these limits, for
the value and for the increase from baseline. The numbers are made up, because those of the public
study are far too high.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adeg = pd.read_csv("data/adeg.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adeg,
    within="PARAM",
    where={"AVISITN": ">1"},
    percent_of="PARAM",
    flags={
        "Longer than 450 ms": {"AVAL": ">450"},
        "Longer than 480 ms": {"AVAL": ">480"},
        "Longer than 500 ms": {"AVAL": ">500"},
        "Increase of more than 30 ms": {"CHG": ">30"},
        "Increase of more than 60 ms": {"CHG": ">60"},
    },
    labels={"PARAM": "test"},
)

report = (
    tr.Report(table)
    .title("Table 14.3.5.5", "QTc interval above the limits", "Safety population")
    .footnote("QTcF, QT interval corrected by the formula of Fridericia.")
)
report.save("ecg.pdf", "ecg.docx", "ecg.rtf")
