import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adlbhy = pl.read_csv("data/adlbhy.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# R2ANRHI is the value divided by the upper limit of normal
highest = adlbhy.pivot(
    "PARAMCD", index="USUBJID", values="R2ANRHI", aggregate_function="max"
)
highest = highest.with_columns(ALT_AST=pl.max_horizontal("ALT", "AST")).drop_nulls()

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
