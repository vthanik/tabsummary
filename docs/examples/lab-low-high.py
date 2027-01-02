"""Values below or above the normal range, by group of tests

The patients with a value below or above the normal range at any visit after baseline. 100% is the patients
with a value of this test after baseline. A patient with a low and a high value is in both rows.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
groups = {
    "ALT": "Liver function",
    "BILI": "Liver function",
    "CREAT": "Kidney function",
    "CA": "Electrolytes",
    "K": "Electrolytes",
}
adlb["LBCAT"] = adlb["PARAMCD"].map(groups)
(
    safety.table(
        adlb,
        row_groups=["LBCAT", "PARAM"],
        where={"AVISITN": ">1", "ANRIND": "not missing"},
        total=True,
        denominator="with_record",
        labels={"LBCAT": "Group of tests", "PARAM": "Test"},
        count_stats="n/N (%)",
    )
    .add_count(rows={"Low": {"ANRIND": "LOW"}, "High": {"ANRIND": "HIGH"}})
    .add_footnote("Only values after baseline are used.")
    .title(
        "Table 14.3.4.9",
        "Laboratory values below or above the normal range",
        "Safety population",
    )
    .save(
        "lab-low-high.pdf", "lab-low-high.docx", "lab-low-high.rtf", "lab-low-high.xlsx"
    )
)
