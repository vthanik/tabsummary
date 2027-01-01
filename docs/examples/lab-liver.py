"""Elevated liver tests

Patients above several limits after baseline. 100% is the patients with a value of this test. The last
section needs two conditions: ALT or AST above its limit, and bilirubin above its own limit at most one day
apart. pandas puts the two values into one row, and `add_part` gets these rows as its own `data`.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbhy = pd.read_csv("data/adlbhy.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# R2ANRHI is the value divided by the upper limit of normal
limits = adlbhy[["USUBJID", "PARAMCD", "ADY", "R2ANRHI"]].dropna()
enzyme = limits[limits["PARAMCD"].isin(["ALT", "AST"])]
bilirubin = limits[limits["PARAMCD"] == "BILI"]
# Both values of a subject in one row, if at most one day lies between them
both = enzyme.merge(bilirubin, on="USUBJID", suffixes=("", "_BILI"))
both = both[(both["ADY"] - both["ADY_BILI"]).abs() <= 1]


def above(*times):
    return {f"Above {k} x ULN": {"R2ANRHI": f">{k}"} for k in times}


(
    safety.table(limits, total=True, percent_of="with a record")
    .add_part("ALT or AST", where={"PARAMCD": ["ALT", "AST"]})
    .add_count(rows=above(3, 5, 10, 20))
    .add_part("Bilirubin", where={"PARAMCD": "BILI"})
    .add_count(rows=above(1.5, 2))
    .add_part("Alkaline phosphatase", where={"PARAMCD": "ALKPH"})
    .add_count(rows=above(1.5))
    .add_part("ALT or AST, and bilirubin within one day", data=both)
    .add_count(
        rows={
            "Above 3 x and 1.5 x ULN": {"R2ANRHI": ">3", "R2ANRHI_BILI": ">1.5"},
            "Above 3 x and 2 x ULN": {"R2ANRHI": ">3", "R2ANRHI_BILI": ">2"},
        }
    )
    .add_footnote("Only values after baseline are used.")
    .add_footnote({"ULN": "upper limit of normal"})
    .title("Table 14.3.4.10", "Liver tests above the limits", "Safety population")
    .save("lab-liver.pdf", "lab-liver.docx", "lab-liver.rtf", "lab-liver.xlsx")
)
