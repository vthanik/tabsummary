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
    safety.table(limits, total=True, percent_of="with a record")
    .add_part("ALT or AST", where={"PARAMCD": ["ALT", "AST"]})
    .add_count(
        rows={
            "Above 3 x ULN": {"R2ANRHI": ">3"},
            "Above 5 x ULN": {"R2ANRHI": ">5"},
            "Above 10 x ULN": {"R2ANRHI": ">10"},
            "Above 20 x ULN": {"R2ANRHI": ">20"},
        }
    )
    .add_part("Bilirubin", where={"PARAMCD": "BILI"})
    .add_count(label="Above 1.5 x ULN", where={"R2ANRHI": ">1.5"})
    .add_count(label="Above 2 x ULN", where={"R2ANRHI": ">2"})
    .add_part("Alkaline phosphatase", where={"PARAMCD": "ALKPH"})
    .add_count(label="Above 1.5 x ULN", where={"R2ANRHI": ">1.5"})
    .add_part("ALT or AST, and bilirubin within one day", data=both)
    .add_count(
        label="Above 3 x and 1.5 x ULN", where={"R2ANRHI": ">3", "R2ANRHI_BILI": ">1.5"}
    )
    .add_count(
        label="Above 3 x and 2 x ULN", where={"R2ANRHI": ">3", "R2ANRHI_BILI": ">2"}
    )
    .add_footnote("Only values after baseline are used.")
    .add_footnote({"ULN": "upper limit of normal"})
    .title("Table 14.3.4.10", "Liver tests above the limits", "Safety population")
    .save("lab-liver.pdf", "lab-liver.xlsx")
)
