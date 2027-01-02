"""Elevated liver tests

Patients above several limits after baseline. 100% is the patients with a value of this test. The last
row group needs two conditions: ALT or AST above its limit, and bilirubin above its own limit at most one day
apart. pandas puts the two values into one row, and the last step gets these rows as its own `data`.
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

(
    safety.table(limits, total=True, denominator="with_record", count_stats="n/N (%)")
    .add_count(
        label="ALT or AST",
        where={"PARAMCD": ["ALT", "AST"]},
        rows={
            "Above 3 x ULN": {"R2ANRHI": ">3"},
            "Above 5 x ULN": {"R2ANRHI": ">5"},
            "Above 10 x ULN": {"R2ANRHI": ">10"},
            "Above 20 x ULN": {"R2ANRHI": ">20"},
        },
    )
    .add_count(
        label="Bilirubin",
        where={"PARAMCD": "BILI"},
        rows={
            "Above 1.5 x ULN": {"R2ANRHI": ">1.5"},
            "Above 2 x ULN": {"R2ANRHI": ">2"},
        },
    )
    .add_count(
        label="Alkaline phosphatase",
        where={"PARAMCD": "ALKPH"},
        rows={"Above 1.5 x ULN": {"R2ANRHI": ">1.5"}},
    )
    .add_count(
        label="ALT or AST, and bilirubin within one day",
        data=both,
        rows={
            "Above 3 x and 1.5 x ULN": {"R2ANRHI": ">3", "R2ANRHI_BILI": ">1.5"},
            "Above 3 x and 2 x ULN": {"R2ANRHI": ">3", "R2ANRHI_BILI": ">2"},
        },
    )
    .add_footnote("Only values after baseline are used.")
    .add_footnote({"ULN": "upper limit of normal"})
    .title("Table 14.3.4.10", "Liver tests above the limits", "Safety population")
    .save("lab-liver.pdf", "lab-liver.docx", "lab-liver.rtf", "lab-liver.xlsx")
)
