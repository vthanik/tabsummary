import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adlbgr = pl.read_csv("data/adlbgr.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)
groups = {
    "Hematology": ["LYMPH", "PLAT", "WBC"],
    "Liver function": ["ALKPH", "ALT", "AST", "BILI", "GGT"],
    "Metabolism": ["CA", "SODIUM"],
}
group_of = {test: name for name, tests in groups.items() for test in tests}
adlbgr = adlbgr.with_columns(
    LBCAT=pl.col("PARAMCD").replace_strict(group_of, default=None)
)
(
    safety.table(
        adlbgr,
        columns="ATOXGR",
        row_groups="LBCAT",
        pages="TRT01A",
        denominator_by="PARAM",
        per_subject={"ATOXGR": "highest"},
        levels={"ATOXGR": {f"Grade {grade}": grade for grade in range(5)}},
        labels={"LBCAT": "Panel", "PARAM": "Laboratory test"},
    )
    .add_count("PARAM")
    .add_denominator()
    .add_footnote("N = patients with a value of this test after baseline.")
    .title(
        "Table 14.3.4.8", "Worst laboratory grade after baseline", "Safety population"
    )
    .save(
        "lab-grade-columns.pdf",
        "lab-grade-columns.docx",
        "lab-grade-columns.rtf",
        "lab-grade-columns.xlsx",
    )
)
