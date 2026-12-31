"""Values below or above the normal range, by group of tests

The first row of each test has the number of patients with a value after baseline, and this is 100%.
A patient with a low and a high value is in both rows.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}, total=True
)

groups = {
    "ALT": "Liver function",
    "BILI": "Liver function",
    "CREAT": "Kidney function",
    "CA": "Electrolytes",
    "K": "Electrolytes",
}
adlb["LBCAT"] = adlb["PARAMCD"].map(groups)
after_baseline = adlb[(adlb["AVISITN"] > 1) & adlb["ANRIND"].notna()]

table = safety.counts(
    after_baseline,
    within={"LBCAT": "Group of tests", "PARAM": "Test"},
    flags={"Low": {"ANRIND": "LOW"}, "High": {"ANRIND": "HIGH"}},
    percent_of="PARAM",
    top_rows={"N": "n"},
)

report = (
    tr.Report(table)
    .title(
        "Table 14.3.4.9",
        "Laboratory values below or above the normal range",
        "Safety population",
    )
    .footnote(
        "N = patients with a value of this test after baseline, 100% of the test."
    )
)
report.save("lab-low-high.pdf", "lab-low-high.docx", "lab-low-high.rtf")
