"""Laboratory shift with a row for missing values

The category at baseline and the category at each visit. 100% is the patients with this category at baseline,
and their number N stands beside it. Patients without a value at the visit have a row of their own, so the
rows of each block add up to N.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
alt = adlb[adlb["PARAMCD"] == "ALT"]
visits = alt.loc[alt["AVISITN"] > 1, ["AVISIT", "AVISITN"]].drop_duplicates()
start = alt[["USUBJID", "BNRIND"]].dropna().drop_duplicates()
values = alt[["USUBJID", "AVISIT", "ANRIND"]]
# one row for each patient and visit, also without a value at the visit
every = start[["USUBJID"]].merge(visits, how="cross").merge(values, how="left")
# the category at baseline belongs to the patient
safety = ts.subject_data(
    adsl.merge(start), id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}
)
order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
(
    safety.table(
        every,
        row_groups=["AVISIT", "BNRIND"],
        levels={
            "AVISIT": "AVISITN",
            "BNRIND": order,
            "ANRIND": {**order, "Missing": None},
        },
        labels={"AVISIT": "Visit", "BNRIND": "Baseline", "ANRIND": "At the visit"},
    )
    .add_count("ANRIND")
    .page_breaks(keep_together="AVISIT")
    .title(
        "Table 14.3.4.13",
        "Alanine aminotransferase: shift from baseline",
        "Safety population",
    )
    .save(
        "lab-shift-missing.pdf",
        "lab-shift-missing.docx",
        "lab-shift-missing.rtf",
        "lab-shift-missing.xlsx",
    )
)
