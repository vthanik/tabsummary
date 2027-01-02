"""Urinalysis: increase from baseline

Results such as Trace, 1+ and 2+ have an order. The table counts the patients whose worst result after
baseline is higher than at baseline, and shows the result they came to. 100% is the patients with a result of
this test. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adur = pd.read_csv("data/adur.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# The result after baseline if it is higher, otherwise "None"
adur["INCREASE"] = adur["AVALC"].where(adur["AVALN"] > adur["BASEN"], "None")
(
    safety.table(adur, denominator="with_record", count_stats="n/N (%)")
    .add_count(
        label="Occult blood",
        where={"PARAM": "Occult blood"},
        rows={
            "No change or decrease": {"INCREASE": "None"},
            "Any increase": {"INCREASE": ["Small", "Moderate"]},
            "Increase to Small": {"INCREASE": "Small"},
            "Increase to Moderate": {"INCREASE": "Moderate"},
        },
    )
    .add_count(
        label="Protein",
        where={"PARAM": "Protein"},
        rows={
            "No change or decrease": {"INCREASE": "None"},
            "Any increase": {"INCREASE": ["Trace", "1+", "2+"]},
            "Increase to Trace": {"INCREASE": "Trace"},
            "Increase to 1+": {"INCREASE": "1+"},
            "Increase to 2+": {"INCREASE": "2+"},
        },
    )
    .title(
        "Table 14.3.4.14",
        "Urinalysis: increase from baseline to the worst result",
        "Safety population",
    )
    .save("urinalysis.pdf", "urinalysis.docx", "urinalysis.rtf", "urinalysis.xlsx")
)
