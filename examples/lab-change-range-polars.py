import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adlb = pl.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
now, baseline = pl.col("ANRIND"), pl.col("BNRIND")
same = (now == baseline) | (now == "NORMAL")
adlb = adlb.with_columns(CHANGE=pl.when(same).then(pl.lit("SAME")).otherwise(now))
(
    safety.table(
        adlb,
        columns="CHANGE",
        sections=["PARAM", "AVISIT"],
        where={
            "PARAMCD": ["ALT", "BILI", "CREAT"],
            "AVISITN": ">1",
            "CHANGE": "not missing",
        },
        percent_of=ts.ROW,
        levels={
            "TRT01A": ["Placebo", "Low Dose", "High Dose"],
            "AVISIT": "AVISITN",
            "CHANGE": {
                "To low": "LOW",
                "To normal or no change": "SAME",
                "To high": "HIGH",
            },
        },
        labels={
            "TRT01A": "Treatment",
            "PARAM": "Test",
            "AVISIT": "Visit",
            "CHANGE": "Change from baseline",
        },
        count_stats="n/N (%)",
    )
    .add_count("TRT01A")
    .section_labels(own_column=True)
    .column_labels(n=False)
    .page_breaks(keep_together="PARAM")
    .title(
        "Table 14.3.4.10",
        "Laboratory: change against the normal range",
        "Safety population",
    )
    .save(
        "lab-change-range.pdf",
        "lab-change-range.docx",
        "lab-change-range.rtf",
        "lab-change-range.xlsx",
    )
)
