import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adlbgr = pl.read_csv("data/adlbgr.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
before, later = pl.col("BTOXGR"), pl.col("ATOXGR")
known = adlbgr.drop_nulls(["BTOXGR", "ATOXGR"]).with_columns(
    INCREASE=pl.when(later > before).then(later).otherwise(0)
)
(
    safety.table(
        known,
        columns="INCREASE",
        sections="PARAM",
        where={"PARAMCD": ["WBC", "LYMPH", "PLAT", "ALT", "AST", "BILI"]},
        percent_of=ts.ROW,
        levels={
            "TRT01A": ["Placebo", "Low Dose", "High Dose"],
            "INCREASE": {
                "No increase": 0,
                "Any increase": ">0",
                "To grade 2 or higher": ">=2",
                "To grade 3 or higher": ">=3",
            },
        },
        labels={
            "TRT01A": "Treatment",
            "PARAM": "Test",
            "INCREASE": "Increase of the grade",
        },
        count_stats="n/N (%)",
    )
    .add_count("TRT01A")
    .section_labels(own_column=True)
    .column_labels(n=False)
    .title("Table 14.3.4.11", "Laboratory: increase of the grade", "Safety population")
    .save(
        "lab-grade-increase.pdf",
        "lab-grade-increase.docx",
        "lab-grade-increase.rtf",
        "lab-grade-increase.xlsx",
    )
)
