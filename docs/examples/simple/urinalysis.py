import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adur = pd.read_csv("data/adur.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

# INCREASE is the result after baseline if it is higher than at baseline, else "None"
higher = adur["AVALN"] > adur["BASEN"]
adur["INCREASE"] = adur["AVALC"].where(higher, "None")

blood = safety.counts(
    adur,
    flags={
        "No change or decrease": {"INCREASE": "None"},
        "Any increase": {"INCREASE": ["Small", "Moderate"]},
        "  Increase to Small": {"INCREASE": "Small"},
        "  Increase to Moderate": {"INCREASE": "Moderate"},
    },
    where={"PARAM": "Occult blood"},
    top_rows={"n": "n"},
    percent_of="any event",
)
protein = safety.counts(
    adur,
    flags={
        "No change or decrease": {"INCREASE": "None"},
        "Any increase": {"INCREASE": ["Trace", "1+", "2+"]},
        "  Increase to Trace": {"INCREASE": "Trace"},
        "  Increase to 1+": {"INCREASE": "1+"},
        "  Increase to 2+": {"INCREASE": "2+"},
    },
    where={"PARAM": "Protein"},
    top_rows={"n": "n"},
    percent_of="any event",
)
table = ts.combine({"Occult blood": blood, "Protein": protein}).blank_lines()

report = tr.Report(table).title(
    "Table 14.3.4.14",
    "Urinalysis: increase from baseline to the worst result",
    "Safety population",
)
report.save("urinalysis.pdf")
