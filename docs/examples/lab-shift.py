"""Laboratory shift from baseline

The shift from the baseline category to the highest category after baseline. Each row shows the patients of
one baseline category: for example, how many patients with a normal value at baseline had a high value later.
100% is all patients of the treatment.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
(
    safety.table(
        adlb,
        columns=["TRT01A", "ANRIND"],
        row_groups="PARAM",
        where={"PARAMCD": ["ALT", "BILI", "CREAT"], "AVISITN": ">1"},
        per_subject={"ANRIND": ["LOW", "NORMAL", "HIGH"]},
        levels={"BNRIND": order, "ANRIND": order},
        labels={
            "PARAM": "Parameter",
            "BNRIND": "Baseline",
            "ANRIND": "Highest value after baseline",
        },
    )
    .add_count("BNRIND")
    .title(
        "Table 14.3.4.2",
        "Shift from baseline to the highest value",
        "Safety population",
    )
    .save("lab-shift.pdf", "lab-shift.docx", "lab-shift.rtf", "lab-shift.xlsx")
)
