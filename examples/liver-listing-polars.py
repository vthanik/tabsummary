import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
liver = pl.read_csv("data/adlbhy.csv")
times = pl.col("R2ANRHI")
flag = (
    pl.when(times >= 5)
    .then(pl.lit(" B"))
    .when(times >= 3)
    .then(pl.lit(" A"))
    .when(times > 1)
    .then(pl.lit(" H"))
    .otherwise(pl.lit(""))
)
days = (
    liver.filter((times >= 3).any().over("USUBJID"))
    .with_columns(
        VALUE=pl.col("AVAL").map_elements("{:.0f}".format, pl.String) + flag,
        TIMES=times.map_elements("{:.2f}".format, pl.String),
    )
    .pivot("PARAMCD", index=["USUBJID", "ADY"], values=["VALUE", "TIMES"])
    .rename(lambda name: "_".join(reversed(name.split("_"))))
    .sort("USUBJID", "ADY")
)
tests = {
    "ALT": "ALT (U/L)",
    "AST": "AST (U/L)",
    "ALKPH": "ALP (U/L)",
    "BILI": "Bilirubin (umol/L)",
}
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
(
    safety.listing(
        days,
        row_groups=[["USUBJID", "TRT01A"], ["AGE", "SEX", "RACE"]],
        columns=["ADY", *([f"{test}_VALUE", f"{test}_TIMES"] for test in tests)],
        labels={
            "USUBJID": "Patient",
            "TRT01A": "Treatment",
            "AGE": "Age",
            "SEX": "Sex",
            "RACE": "Race",
            "ADY": "Day",
            **{f"{test}_VALUE": label for test, label in tests.items()},
            **{f"{test}_TIMES": "x ULN" for test in tests},
        },
    )
    .page(width="100%")
    .page_header(right="Page {page} of {pages}")
    .add_footnote(
        "x ULN = times the upper limit of normal. H = above the limit, "
        "A = at least 3 x ULN, B = at least 5 x ULN."
    )
    .title(
        "Listing 16.2.8.3",
        "Liver tests of patients with a value of at least 3 x ULN",
        "Safety population",
    )
    .save(
        "liver-listing.pdf",
        "liver-listing.docx",
        "liver-listing.rtf",
        "liver-listing.xlsx",
    )
)
