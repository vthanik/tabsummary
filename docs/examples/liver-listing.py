"""Listing of liver tests over time, with flags beside the values

All liver tests of the patients who had a value of at least three times the upper limit of normal (ULN). A list inside
`columns` or `row_groups` is one column, so each cell has the value and, below it, how many times the limit it is. The
letter behind a value is a flag. The patient, with the treatment, age, sex and race, prints once, and again on
each new page. The data have a row for each test, so `pivot` puts the tests of one day beside each other first.
"""

import numpy as np
import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
liver = pd.read_csv("data/adlbhy.csv")
high = liver.loc[liver["R2ANRHI"] >= 3, "USUBJID"]
liver = liver[liver["USUBJID"].isin(high)]
times = liver["R2ANRHI"]
flag = np.select([times >= 5, times >= 3, times > 1], [" B", " A", " H"], "")
liver["VALUE"] = liver["AVAL"].map("{:.0f}".format) + flag
liver["TIMES"] = times.map("{:.2f}".format)
days = liver.pivot(
    index=["USUBJID", "ADY"], columns="PARAMCD", values=["VALUE", "TIMES"]
)
days.columns = [f"{test}_{what}" for what, test in days.columns]
tests = {
    "ALT": "ALT (U/L)",
    "AST": "AST (U/L)",
    "ALKPH": "ALP (U/L)",
    "BILI": "Bilirubin (umol/L)",
}
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
(
    safety.listing(
        days.reset_index(),
        row_groups=[["USUBJID", "TRT01A"], ["AGE", "SEX", "RACE"]],
        columns=["ADY", *([f"{test}_VALUE", f"{test}_TIMES"] for test in tests)],
        labels={
            "USUBJID": "Patient",
            "TRT01A": "Treatment",
            "AGE": "Age",
            "SEX": "Sex",
            "RACE": "Race",
            "ADY": "Day",
            **{f"{test}_VALUE": label for test, label in tests.items()},
            **{f"{test}_TIMES": "x ULN" for test in tests},
        },
    )
    .page(width="100%")
    .page_header(right="Page {page} of {pages}")
    .add_footnote(
        "x ULN = times the upper limit of normal. H = above the limit, "
        "A = at least 3 x ULN, B = at least 5 x ULN."
    )
    .title(
        "Listing 16.2.8.3",
        "Liver tests of patients with a value of at least 3 x ULN",
        "Safety population",
    )
    .save(
        "liver-listing.pdf",
        "liver-listing.docx",
        "liver-listing.rtf",
        "liver-listing.xlsx",
    )
)
