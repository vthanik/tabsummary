"""Laboratory: change to low, normal or high

Compared with the normal range, a value can become low, become high, or stay as it was (or come back to
normal). Values without a category are left out, so n counts the patients with a value at the visit. The
column `CHANGE` is made from the category at baseline and the category at the visit.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv").merge(adsl[["USUBJID", "TRT01A"]])
everybody = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})

same = adlb["ANRIND"] == adlb["BNRIND"]
adlb["CHANGE"] = adlb["ANRIND"].mask(same | (adlb["ANRIND"] == "NORMAL"), "SAME")
adlb["CHANGE"] = adlb["CHANGE"].mask(adlb["ANRIND"].isna())

table = (
    everybody.crosstab(
        adlb,
        rows={"TRT01A": "Treatment"},
        columns={"CHANGE": "Change from baseline, n (%)"},
        within={"PARAM": "Test", "AVISIT": "Visit"},
        where={"PARAMCD": ["ALT", "BILI", "CREAT"], "AVISITN": ">1", "CHANGE": "!="},
        levels={
            "TRT01A": ["Placebo", "Low Dose", "High Dose"],
            "CHANGE": {
                "To low": "LOW",
                "To normal or no change": "SAME",
                "To high": "HIGH",
            },
        },
        percent_of="row",
        total={"first column": "n"},
    )
    .headings("column")
    .blank_lines(after="AVISIT")
)

report = tr.Report(table).title(
    "Table 14.3.4.10",
    "Laboratory: change against the normal range",
    "Safety population",
)
report.save("lab-change-range.pdf", "lab-change-range.docx", "lab-change-range.rtf")
