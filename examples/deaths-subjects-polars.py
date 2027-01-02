import polars as pl
import tabreport as tr

adsl = pl.read_csv("data/cancer_adsl.csv")
adae = pl.read_csv("data/cancer_adae.csv")
fatal = adae.filter(pl.col("AEOUT") == "Fatal")
cause = (
    pl.when(pl.col("USUBJID").is_in(fatal["USUBJID"].to_list()))
    .then(pl.lit("Adverse event"))
    .otherwise(pl.lit("Disease under study"))
)
table = (
    adsl.drop_nulls("DTHMONTH")
    .group_by("TRT01P", CAUSE=cause)
    .agg(n=pl.len(), SUBJECTS=pl.col("USUBJID").str.join(", "))
    .sort("CAUSE", "TRT01P")
)
(
    tr.Report(table, row_labels="TRT01P", sections="CAUSE")
    .section_labels(own_column=True)
    .column_labels(row_labels="Treatment")
    .column_labels({"CAUSE": "Cause of death", "n": "Deaths", "SUBJECTS": "Subjects"})
    .cells(columns="SUBJECTS", width=5)
    .title("Table 14.3.2.3", "Deaths and their causes", "Safety population")
    .save(
        "deaths-subjects.pdf",
        "deaths-subjects.docx",
        "deaths-subjects.rtf",
        "deaths-subjects.xlsx",
    )
)
