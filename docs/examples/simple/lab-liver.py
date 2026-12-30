import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbhy = pd.read_csv("data/adlbhy.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

# R2ANRHI is the value divided by the upper limit of normal
limits = adlbhy[["USUBJID", "PARAMCD", "ADY", "R2ANRHI"]]
enzyme = limits[limits["PARAMCD"].isin(["ALT", "AST"])]
bilirubin = limits[limits["PARAMCD"] == "BILI"]

# Both values of a subject in one row, if at most 30 days lie between them
both = enzyme.merge(bilirubin, on="USUBJID", suffixes=("", "_BILI"))
both = both[(both["ADY"] - both["ADY_BILI"]).abs() <= 30]

enzyme_table = safety.counts(
    enzyme,
    flags={
        "Patients with a value": {},
        "Above 3 x ULN": {"R2ANRHI": ">3"},
        "Above 5 x ULN": {"R2ANRHI": ">5"},
        "Above 10 x ULN": {"R2ANRHI": ">10"},
        "Above 20 x ULN": {"R2ANRHI": ">20"},
    },
    percent_of="any event",
)
bilirubin_table = safety.counts(
    bilirubin,
    flags={"Patients with a value": {}, "Above 2 x ULN": {"R2ANRHI": ">2"}},
    percent_of="any event",
)
both_table = safety.counts(
    both,
    flags={
        "Patients with a value": {},
        "Above 3 x and 2 x ULN": {"R2ANRHI": ">3", "R2ANRHI_BILI": ">2"},
    },
    percent_of="any event",
)

table = ts.combine(
    {
        "ALT or AST": enzyme_table,
        "Bilirubin": bilirubin_table,
        "ALT or AST, and bilirubin within 30 days": both_table,
    }
)
old = "Percentages are based on subjects with at least one record in the data."
new = "Percentages are based on subjects with a non-missing value."
table = table.texts({old: new}).abbreviations({"ULN": "upper limit of normal"})

report = tr.Report(table).title(
    "Table 14.3.4.6", "Liver tests above the limits", "Safety population"
)
report.save("lab-liver.pdf")
