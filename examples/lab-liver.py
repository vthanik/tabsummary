"""Elevated liver tests

The last section combines two conditions: ALT or AST above its limit, and bilirubin above its own limit
within 30 days. pandas joins the two values in one row, and `combine` stacks the three tables.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbhy = pd.read_csv("data/adlbhy.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

limits = adlbhy[["USUBJID", "PARAMCD", "ADY", "R2ANRHI"]]
enzyme = limits[limits["PARAMCD"].isin(["ALT", "AST"])]
bilirubin = limits[limits["PARAMCD"] == "BILI"]
both = enzyme.merge(bilirubin, on="USUBJID", suffixes=("", "_BILI"))
both = both[(both["ADY"] - both["ADY_BILI"]).abs() <= 30]


def part(data, flags):
    flags = {"Patients with a value": {}, **flags}
    return safety.counts(data, flags=flags, percent_of="any event")


table = (
    ts.combine(
        {
            "ALT or AST": part(
                enzyme,
                {f"Above {k} x ULN": {"R2ANRHI": f">{k}"} for k in (3, 5, 10, 20)},
            ),
            "Bilirubin": part(bilirubin, {"Above 2 x ULN": {"R2ANRHI": ">2"}}),
            "ALT or AST, and bilirubin within 30 days": part(
                both,
                {"Above 3 x and 2 x ULN": {"R2ANRHI": ">3", "R2ANRHI_BILI": ">2"}},
            ),
        }
    )
    .texts(
        {
            "Percentages are based on subjects with at least one record in the data.": (
                "Percentages are based on subjects with a non-missing value."
            )
        }
    )
    .abbreviations({"ULN": "upper limit of normal"})
)

report = tr.Report(table).title(
    "Table 14.3.4.6", "Liver tests above the limits", "Safety population"
)
report.save("lab-liver.pdf", "lab-liver.docx", "lab-liver.rtf")
