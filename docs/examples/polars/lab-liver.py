import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adlbhy = pl.read_csv("data/adlbhy.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# R2ANRHI is the value divided by the upper limit of normal
limits = adlbhy.select("USUBJID", "PARAMCD", "ADY", "R2ANRHI").drop_nulls()
enzyme = limits.filter(pl.col("PARAMCD").is_in(["ALT", "AST"]))
bilirubin = limits.filter(pl.col("PARAMCD") == "BILI")
# Both values of a subject in one row, if at most one day lies between them
both = enzyme.join(bilirubin, on="USUBJID", suffix="_BILI")
both = both.filter((pl.col("ADY") - pl.col("ADY_BILI")).abs() <= 1)

(
    safety.table(limits, total=True, denominator="with_record", count_stats="n/N (%)")
    .add_count(
        label="ALT or AST",
        where={"PARAMCD": ["ALT", "AST"]},
        rows={
            "Above 3 x ULN": {"R2ANRHI": ">3"},
            "Above 5 x ULN": {"R2ANRHI": ">5"},
            "Above 10 x ULN": {"R2ANRHI": ">10"},
            "Above 20 x ULN": {"R2ANRHI": ">20"},
        },
    )
    .add_count(
        label="Bilirubin",
        where={"PARAMCD": "BILI"},
        rows={
            "Above 1.5 x ULN": {"R2ANRHI": ">1.5"},
            "Above 2 x ULN": {"R2ANRHI": ">2"},
        },
    )
    .add_count(
        label="Alkaline phosphatase",
        where={"PARAMCD": "ALKPH"},
        rows={"Above 1.5 x ULN": {"R2ANRHI": ">1.5"}},
    )
    .add_count(
        label="ALT or AST, and bilirubin within one day",
        data=both,
        rows={
            "Above 3 x and 1.5 x ULN": {"R2ANRHI": ">3", "R2ANRHI_BILI": ">1.5"},
            "Above 3 x and 2 x ULN": {"R2ANRHI": ">3", "R2ANRHI_BILI": ">2"},
        },
    )
    .add_footnote("Only values after baseline are used.")
    .add_footnote({"ULN": "upper limit of normal"})
    .title("Table 14.3.4.10", "Liver tests above the limits", "Safety population")
    .save("lab-liver.pdf", "lab-liver.docx", "lab-liver.rtf", "lab-liver.xlsx")
)
