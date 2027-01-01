"""Laboratory shift at each visit, one page for each treatment

The rows show the category at baseline and the columns the category at the visit. Both have a total. 100% is
the patients with a value of this test at the visit, so the percentages of one visit add up to 100.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
arms = ["Placebo", "Low Dose", "High Dose"]
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}, levels={"TRT01A": arms}
)
order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
(
    safety.table(
        adlb,
        columns="ANRIND",
        sections=["PARAM", "AVISIT"],
        pages="TRT01A",
        where={
            "PARAMCD": ["ALT", "BILI", "CREAT"],
            "AVISITN": ">1",
            "ANRIND": "not missing",
        },
        percent_of="AVISIT",
        levels={
            "AVISIT": "AVISITN",
            "BNRIND": order,
            "ANRIND": {**order, "Total": [*order.values()]},
        },
        labels={
            "TRT01A": "Treatment",
            "PARAM": "Test",
            "AVISIT": "Visit",
            "BNRIND": "Baseline",
            "ANRIND": "At the visit",
        },
    )
    .add_count("BNRIND")
    .add_count(label="Total")
    .section_headings("column")
    .blank_lines(after="AVISIT")
    .page_breaks(keep_together="PARAM")
    .title(
        "Table 14.3.4.12",
        "Laboratory shift from baseline at each visit",
        "Safety population",
    )
    .save(
        "lab-shift-visits.pdf",
        "lab-shift-visits.docx",
        "lab-shift-visits.rtf",
        "lab-shift-visits.xlsx",
    )
)
