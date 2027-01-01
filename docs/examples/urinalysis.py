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
results = {"Occult blood": ["Small", "Moderate"], "Protein": ["Trace", "1+", "2+"]}
table = safety.table(adur, percent_of="with a record")
for test, words in results.items():
    table = table.add_part(test, where={"PARAM": test}).add_count(
        rows={
            "No change or decrease": {"INCREASE": "None"},
            "Any increase": {"INCREASE": words},
            **{f"Increase to {word}": {"INCREASE": word} for word in words},
        }
    )
table.title(
    "Table 14.3.4.14",
    "Urinalysis: increase from baseline to the worst result",
    "Safety population",
).save("urinalysis.pdf", "urinalysis.docx", "urinalysis.rtf", "urinalysis.xlsx")
