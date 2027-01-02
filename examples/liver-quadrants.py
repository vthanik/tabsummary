"""Liver tests: patients in each quadrant of the liver plots

The numbers behind a plot of bilirubin against a liver enzyme. Each patient has one point: the highest value
after the first dose of each test, as a multiple of the upper limit of normal (ULN). pandas makes one row for
each patient with both tests, and these patients are the 100%. A patient in the first row needs a clinical
review. The two highest values can be far apart in time.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbhy = pd.read_csv("data/adlbhy.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# R2ANRHI is the value divided by the upper limit of normal
highest = adlbhy.pivot_table("R2ANRHI", "USUBJID", "PARAMCD", "max")
highest["ALT_AST"] = highest[["ALT", "AST"]].max(axis=1)
highest = highest.dropna().reset_index()

(
    safety.table(highest, percent_of=ts.WITH_RECORD, count_stats="n/N (%)")
    .add_count(
        label="ALT or AST at least 3 x ULN, bilirubin at least 2 x ULN",
        rows={
            "Both high": {"BILI": ">=2", "ALT_AST": ">=3"},
            "Only bilirubin high": {"BILI": ">=2", "ALT_AST": "<3"},
            "Only the enzyme high": {"BILI": "<2", "ALT_AST": ">=3"},
            "Total": {},
        },
    )
    .add_count(
        label="Alkaline phosphatase at least 2 x ULN, bilirubin at least 2 x ULN",
        rows={
            "Both high": {"BILI": ">=2", "ALKPH": ">=2"},
            "Only bilirubin high": {"BILI": ">=2", "ALKPH": "<2"},
            "Only the enzyme high": {"BILI": "<2", "ALKPH": ">=2"},
            "Total": {},
        },
    )
    .add_footnote({"ULN": "upper limit of normal"})
    .title("Table 14.3.4.22", "High liver tests by quadrant", "Safety population")
    .save(
        "liver-quadrants.pdf",
        "liver-quadrants.docx",
        "liver-quadrants.rtf",
        "liver-quadrants.xlsx",
    )
)
