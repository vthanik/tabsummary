import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/cancer_adsl.csv")
adae = pl.read_csv("data/cancer_adae.csv")
# related, grade 3 or higher, in the first 21 days
toxic = adae.filter(
    pl.col("AETOXGR") >= 3, pl.col("AEREL") == "Y", pl.col("ASTDY") <= 21
)
treated = pl.col("TRTDURM") * 30.4 >= 21
adsl = adsl.with_columns(
    EVALUABLE=treated | pl.col("USUBJID").is_in(toxic["USUBJID"].to_list())
)
evaluable = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"EVALUABLE": True})
(
    evaluable.table(toxic, labels={"AEDECOD": "Toxicity"})
    .add_count(rows="Subjects with a dose-limiting toxicity")
    .add_count("AEDECOD", sort=ts.FREQUENCY)
    .title("Table 14.3.1.14", "Dose-limiting toxicities", "Evaluable subjects")
    .save(
        "dose-limiting-toxicity.pdf",
        "dose-limiting-toxicity.docx",
        "dose-limiting-toxicity.rtf",
        "dose-limiting-toxicity.xlsx",
    )
)
