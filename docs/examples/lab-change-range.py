"""Laboratory: change to low, normal or high

Compared with the normal range, a value can become low, become high, or stay as it was (or come back to
normal). N is the number of patients with a value at the visit, and 100% of the row. The column `CHANGE` is
made from the category at baseline and the category at the visit.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
same = adlb["ANRIND"] == adlb["BNRIND"]
adlb["CHANGE"] = adlb["ANRIND"].mask(same | (adlb["ANRIND"] == "NORMAL"), "SAME")
adlb["CHANGE"] = adlb["CHANGE"].mask(adlb["ANRIND"].isna())
(
    safety.table(
        adlb,
        columns="CHANGE",
        sections=["PARAM", "AVISIT"],
        where={
            "PARAMCD": ["ALT", "BILI", "CREAT"],
            "AVISITN": ">1",
            "CHANGE": "not missing",
        },
        percent_of="TRT01A",
        levels={
            "TRT01A": ["Placebo", "Low Dose", "High Dose"],
            "AVISIT": "AVISITN",
            "CHANGE": {
                "To low": "LOW",
                "To normal or no change": "SAME",
                "To high": "HIGH",
            },
        },
        labels={
            "TRT01A": "Treatment",
            "PARAM": "Test",
            "AVISIT": "Visit",
            "CHANGE": "Change from baseline",
        },
    )
    .add_count("TRT01A")
    .section_headings("column")
    .column_headings(n=False)
    .blank_lines(after="AVISIT")
    .page_breaks(keep_together="PARAM")
    .title(
        "Table 14.3.4.10",
        "Laboratory: change against the normal range",
        "Safety population",
    )
    .save(
        "lab-change-range.pdf",
        "lab-change-range.docx",
        "lab-change-range.rtf",
        "lab-change-range.xlsx",
    )
)
