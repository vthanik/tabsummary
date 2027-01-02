import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adur = pl.read_csv("data/adur.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# The result after baseline if it is higher, otherwise "None"
higher = pl.col("AVALN") > pl.col("BASEN")
adur = adur.with_columns(
    INCREASE=pl.when(higher).then(pl.col("AVALC")).otherwise(pl.lit("None"))
)
(
    safety.table(adur, percent_of=ts.WITH_RECORD, count_stats="n/N (%)")
    .add_count(
        label="Occult blood",
        where={"PARAM": "Occult blood"},
        rows={
            "No change or decrease": {"INCREASE": "None"},
            "Any increase": {"INCREASE": ["Small", "Moderate"]},
            "Increase to Small": {"INCREASE": "Small"},
            "Increase to Moderate": {"INCREASE": "Moderate"},
        },
    )
    .add_count(
        label="Protein",
        where={"PARAM": "Protein"},
        rows={
            "No change or decrease": {"INCREASE": "None"},
            "Any increase": {"INCREASE": ["Trace", "1+", "2+"]},
            "Increase to Trace": {"INCREASE": "Trace"},
            "Increase to 1+": {"INCREASE": "1+"},
            "Increase to 2+": {"INCREASE": "2+"},
        },
    )
    .title(
        "Table 14.3.4.14",
        "Urinalysis: increase from baseline to the worst result",
        "Safety population",
    )
    .save("urinalysis.pdf", "urinalysis.docx", "urinalysis.rtf", "urinalysis.xlsx")
)
