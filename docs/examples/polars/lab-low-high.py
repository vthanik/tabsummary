import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adlb = pl.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
groups = {
    "ALT": "Liver function",
    "BILI": "Liver function",
    "CREAT": "Kidney function",
    "CA": "Electrolytes",
    "K": "Electrolytes",
}
adlb = adlb.with_columns(LBCAT=pl.col("PARAMCD").replace_strict(groups, default=None))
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
