import polars as pl
import tabreport as tr

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv").with_columns(FIRST=pl.lit(1))
adae = pl.read_csv("data/adae.csv")
adlbhy = pl.read_csv("data/adlbhy.csv")
tests = {"ALT": "ALT", "AST": "AST", "ALKPH": "ALP", "BILI": "Bilirubin"}
adlbhy = adlbhy.with_columns(TEST=pl.col("PARAMCD").replace_strict(tests, default=None))
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

figure = safety.plot.profile(
    subject="01-708-1286",
    panels={
        "Liver tests (x ULN)": {
            "data": adlbhy,
            "value": "R2ANRHI",
            "day": "ADY",
            "color": "TEST",
            "high": 1,
        },
        "Treatment": {
            "data": adsl,
            "start": "FIRST",
            "end": "TRTDURD",
            "text": "TRT01A",
        },
        "Adverse events": {
            "data": adae,
            "start": "ASTDY",
            "end": "AENDY",
            "text": "AEDECOD",
        },
    },
    labels={"TEST": "Test"},
)
tr.Report(figure).title(
    "Figure 14.3.4.15", "Liver tests and adverse events of one patient"
).save(
    "figure-profile-liver.pdf",
    "figure-profile-liver.docx",
    "figure-profile-liver.rtf",
    "figure-profile-liver.xlsx",
)
