import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adlbgr = pl.read_csv("data/adlbgr.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
panels = {
    "WBC": "Hematology",
    "LYMPH": "Hematology",
    "PLAT": "Hematology",
    "ALT": "Liver function",
    "AST": "Liver function",
    "BILI": "Liver function",
}
adlbgr = adlbgr.with_columns(
    PANEL=pl.col("PARAMCD").replace_strict(panels, default=None)
)
grades = {"Grade 0": 0, "Grade 1": 1, "Grade 2": 2, "Grade 3": 3}
(
    safety.table(
        adlbgr,
        columns="ATOXGR",
        row_groups=["PANEL", "PARAM"],
        pages="TRT01A",
        where={"PARAMCD": [*panels]},
        denominator_by="BTOXGR",
        levels={"BTOXGR": grades, "ATOXGR": grades},
        labels={
            "PANEL": "Panel",
            "PARAM": "Parameter",
            "TRT01A": "Treatment",
            "BTOXGR": "Baseline grade",
            "ATOXGR": "Worst grade after baseline",
        },
    )
    .add_count("BTOXGR")
    .add_denominator()
    .page(orientation="portrait")
    .page_header(right="Page {page} of {pages}")
    .title(
        "Table 14.3.4.6",
        "Laboratory shift from baseline to the worst grade",
        "Safety population",
    )
    .save(
        "lab-shift-grade.pdf",
        "lab-shift-grade.docx",
        "lab-shift-grade.rtf",
        "lab-shift-grade.xlsx",
    )
)
