"""Elevated liver tests

N in each section is the number of patients with a value, and 100% of the section. The last section
combines two conditions: ALT or AST above its limit, and bilirubin above its own limit at most one day
apart. pandas joins the two values in one row, and `combine` stacks the tables.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbhy = pd.read_csv("data/adlbhy.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}, total=True
)

limits = adlbhy[["USUBJID", "PARAMCD", "ADY", "R2ANRHI"]].dropna()
enzyme = limits[limits["PARAMCD"].isin(["ALT", "AST"])]
bilirubin = limits[limits["PARAMCD"] == "BILI"]
phosphatase = limits[limits["PARAMCD"] == "ALKPH"]
both = enzyme.merge(bilirubin, on="USUBJID", suffixes=("", "_BILI"))
both = both[(both["ADY"] - both["ADY_BILI"]).abs() <= 1]


def above(data, *times):
    flags = {f"Above {k} x ULN": {"R2ANRHI": f">{k}"} for k in times}
    return safety.counts(data, flags=flags, percent_of="any event", top_rows={"N": "n"})


table = ts.combine(
    {
        "ALT or AST": above(enzyme, 3, 5, 10, 20),
        "Bilirubin": above(bilirubin, 1.5, 2),
        "Alkaline phosphatase": above(phosphatase, 1.5),
        "ALT or AST, and bilirubin within one day": safety.counts(
            both,
            flags={
                f"Above 3 x and {k} x ULN": {"R2ANRHI": ">3", "R2ANRHI_BILI": f">{k}"}
                for k in (1.5, 2)
            },
            percent_of="any event",
            top_rows={"N": "n"},
        ),
    }
).abbreviations({"ULN": "upper limit of normal"})

report = (
    tr.Report(table)
    .title("Table 14.3.4.10", "Liver tests above the limits", "Safety population")
    .footnote("N = patients with a value after baseline, 100% of the section.")
)
report.save("lab-liver.pdf", "lab-liver.docx", "lab-liver.rtf")
