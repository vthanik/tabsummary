import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbhy = pd.read_csv("data/adlbhy.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}, total=True
)

# R2ANRHI is the value divided by the upper limit of normal
limits = adlbhy[["USUBJID", "PARAMCD", "ADY", "R2ANRHI"]].dropna()
enzyme = limits[limits["PARAMCD"].isin(["ALT", "AST"])]
bilirubin = limits[limits["PARAMCD"] == "BILI"]
phosphatase = limits[limits["PARAMCD"] == "ALKPH"]

# Both values of a subject in one row, if at most one day lies between them
both = enzyme.merge(bilirubin, on="USUBJID", suffixes=("", "_BILI"))
both = both[(both["ADY"] - both["ADY_BILI"]).abs() <= 1]

enzyme_table = safety.counts(
    enzyme,
    flags={
        "Above 3 x ULN": {"R2ANRHI": ">3"},
        "Above 5 x ULN": {"R2ANRHI": ">5"},
        "Above 10 x ULN": {"R2ANRHI": ">10"},
        "Above 20 x ULN": {"R2ANRHI": ">20"},
    },
    percent_of="any event",
    top_rows={"N": "n"},
)
bilirubin_table = safety.counts(
    bilirubin,
    flags={
        "Above 1.5 x ULN": {"R2ANRHI": ">1.5"},
        "Above 2 x ULN": {"R2ANRHI": ">2"},
    },
    percent_of="any event",
    top_rows={"N": "n"},
)
phosphatase_table = safety.counts(
    phosphatase,
    flags={"Above 1.5 x ULN": {"R2ANRHI": ">1.5"}},
    percent_of="any event",
    top_rows={"N": "n"},
)
both_table = safety.counts(
    both,
    flags={
        "Above 3 x and 1.5 x ULN": {"R2ANRHI": ">3", "R2ANRHI_BILI": ">1.5"},
        "Above 3 x and 2 x ULN": {"R2ANRHI": ">3", "R2ANRHI_BILI": ">2"},
    },
    percent_of="any event",
    top_rows={"N": "n"},
)

table = ts.combine(
    {
        "ALT or AST": enzyme_table,
        "Bilirubin": bilirubin_table,
        "Alkaline phosphatase": phosphatase_table,
        "ALT or AST, and bilirubin within one day": both_table,
    }
).abbreviations({"ULN": "upper limit of normal"})

report = (
    tr.Report(table)
    .title("Table 14.3.4.10", "Liver tests above the limits", "Safety population")
    .footnote("N = patients with a value after baseline, 100% of the section.")
)
report.save("lab-liver.pdf")
