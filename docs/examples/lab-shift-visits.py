"""Laboratory shift at each visit, one page for each treatment

The rows show the category at baseline and the columns the category at the visit. Both have a total. The
percentages of one visit add up to 100. Patients without a value at the visit are left out.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}

reports = []
for arm in ["Placebo", "Low Dose", "High Dose"]:
    safety = ts.subject_data(
        adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y", "TRT01A": arm}
    )
    table = (
        safety.crosstab(
            adlb,
            rows={"BNRIND": "Baseline"},
            columns={"ANRIND": "At the visit, n (%)"},
            within={"PARAM": "Test", "AVISIT": "Visit"},
            where={
                "PARAMCD": ["ALT", "BILI", "CREAT"],
                "AVISITN": ">1",
                "ANRIND": "!=",
            },
            levels={"BNRIND": order, "ANRIND": order},
            percent_of="known",
            total=True,
        )
        .headings("column")
        .blank_lines(after="AVISIT")
    )
    reports.append(
        tr.Report(table).title(
            "Table 14.3.4.12",
            "Laboratory shift from baseline at each visit",
            "Safety population",
        )
    )

tr.save(
    reports, "lab-shift-visits.pdf", "lab-shift-visits.docx", "lab-shift-visits.rtf"
)
