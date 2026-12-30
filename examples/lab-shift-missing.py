"""Laboratory shift with a row for missing values

The visit, the category at baseline and the category at the visit stand in three columns. n is the number of
patients with this category at baseline, and 100% of its rows. Patients without a value at the visit have
their own row, so the rows of each part add up to n.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

# one row for each patient with a baseline value and each visit, also without a value at the visit
alt = adlb[adlb["PARAMCD"] == "ALT"]
visits = alt.loc[alt["AVISITN"] > 1, ["AVISIT", "AVISITN"]].drop_duplicates()
start = alt[["USUBJID", "BNRIND"]].dropna().drop_duplicates()
values = alt[["USUBJID", "AVISIT", "ANRIND"]]
alt = start.merge(visits, how="cross").merge(values, how="left")

table = (
    safety.counts(
        alt,
        flags={
            "Low": {"ANRIND": "LOW"},
            "Normal": {"ANRIND": "NORMAL"},
            "High": {"ANRIND": "HIGH"},
            "Missing": {"ANRIND": None},
        },
        within={"AVISIT": "Visit", "BNRIND": "Baseline"},
        levels={"BNRIND": {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}},
        top_rows={"n": "n"},
        percent_of=["AVISIT", "BNRIND"],
    )
    .headings("column", names=["Visit", "Baseline", "At the visit"])
    .blank_lines(after="BNRIND")
)

report = tr.Report(table).title(
    "Table 14.3.4.13",
    "Alanine aminotransferase: shift from baseline",
    "Safety population",
)
report.save("lab-shift-missing.pdf", "lab-shift-missing.docx", "lab-shift-missing.rtf")
