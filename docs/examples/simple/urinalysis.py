import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adur = pd.read_csv("data/adur.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

# The result after baseline if it is higher, otherwise "None"
higher = adur["AVALN"] > adur["BASEN"]
adur["INCREASE"] = adur["AVALC"].where(higher, "None")

table = safety.table(adur, percent_of="with a record")

table = table.add_part("Occult blood", where={"PARAM": "Occult blood"})
table = table.add_count(
    rows={
        "No change or decrease": {"INCREASE": "None"},
        "Any increase": {"INCREASE": ["Small", "Moderate"]},
        "Increase to Small": {"INCREASE": "Small"},
        "Increase to Moderate": {"INCREASE": "Moderate"},
    }
)

table = table.add_part("Protein", where={"PARAM": "Protein"})
table = table.add_count(
    rows={
        "No change or decrease": {"INCREASE": "None"},
        "Any increase": {"INCREASE": ["Trace", "1+", "2+"]},
        "Increase to Trace": {"INCREASE": "Trace"},
        "Increase to 1+": {"INCREASE": "1+"},
        "Increase to 2+": {"INCREASE": "2+"},
    }
)

table = table.title(
    "Table 14.3.4.14",
    "Urinalysis: increase from baseline to the worst result",
    "Safety population",
)
table.save("urinalysis.pdf", "urinalysis.docx", "urinalysis.rtf", "urinalysis.xlsx")
