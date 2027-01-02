import polars as pl

import tabsummary as ts

pk = pl.read_csv("data/pk_dose.csv")
names = {
    "AUCT": "AUC to the last value (h*ng/mL)",
    "AUCINF": "AUC to infinity (h*ng/mL)",
    "CMAX": "Cmax (ng/mL)",
    "LOGDOSE": "Logarithm of the dose",
}
pk = pk.with_columns(LOGDOSE=pl.col("DOSE").log())
(
    ts.table(pk, id="SUBJECT", labels=names)
    .add_model(
        "linear",
        value=["AUCT", "AUCINF", "CMAX"],
        predictors=["LOGDOSE"],
        log=True,  # takes the logarithm of the value
        stats={
            "n": "n",
            "Slope": "{estimate:.2f}",
            "SE": "{se:.3f}",
            "90% CI": "90% ci",
        },
    )
    .title("Table 14.4.5", "Dose proportionality", "Pharmacokinetic population")
    .save(
        "dose-proportionality.pdf",
        "dose-proportionality.docx",
        "dose-proportionality.rtf",
        "dose-proportionality.xlsx",
    )
)
