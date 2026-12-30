"""Exposure: dose, duration and patient-years

Days on treatment as a numeric summary and in classes, the total dose, the average daily dose, and the sum
of the patient-years. A column can be read twice: `DAYCLASS` is a copy of the days, and `levels` makes
classes of it.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adsl = adsl[adsl["TRTDURD"].notna()]
adsl["DAYCLASS"] = adsl["TRTDURD"]
adsl["YEARS"] = adsl["TRTDURD"] / 365.25
# In the high dose group, the first two weeks and all days after week 24 have 54 mg, the others 81 mg.
adsl["DAILY"] = 54.0
high = adsl["TRT01A"] == "High Dose"
days = adsl["TRTDURD"]
at_81 = days.clip(upper=168) - days.clip(upper=14)
adsl.loc[high, "DAILY"] = 54 + 27 * at_81[high] / days[high]
adsl["TOTALDOSE"] = adsl["DAILY"] * days

treated = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"TRT01A": ["Low Dose", "High Dose"]},
    levels={
        "DAYCLASS": {
            "Less than 4 weeks": "<28",
            "4 weeks to less than 12 weeks": ">=28, <84",
            "12 weeks to less than 24 weeks": ">=84, <168",
            "24 weeks or more": ">=168",
        }
    },
)
table = (
    treated.summary(
        {
            "TRTDURD": "Days on treatment",
            "DAYCLASS": "Duration of treatment",
            "TOTALDOSE": "Total dose (mg)",
            "DAILY": "Average daily dose (mg)",
            "YEARS": "Patient-years",
        }
    )
    .stats({"YEARS": "sum"})
    .precision({"TOTALDOSE": ".0f", "DAILY": ".1f", "YEARS": ".1f"})
    .blank_lines()
)

report = (
    tr.Report(table)
    .title("Table 14.1.8.1", "Exposure to the study drug", "Treated patients")
    .footnote("One patient of the low dose group without an end date is not included.")
)
report.save("exposure-dose.pdf", "exposure-dose.docx", "exposure-dose.rtf")
