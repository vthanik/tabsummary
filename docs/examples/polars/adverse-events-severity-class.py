import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adae = pl.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)
severity = ["MILD", "MODERATE", "SEVERE"]
(
    safety.table(
        adae,
        columns="AESEV",
        pages="TRT01A",
        where={"TRTEMFL": "Y"},
        per_subject={"AESEV": severity},
        levels={
            "AESEV": {
                "Mild": "MILD",
                "Moderate": "MODERATE",
                "Severe": "SEVERE",
                "Moderate/Severe": ["MODERATE", "SEVERE"],
                "Total": severity,
            }
        },
        labels={
            "AEBODSYS": "System organ class",
            "AEDECOD": "Preferred term",
        },
    )
    .add_count(rows="Any event")
    .add_count("AEDECOD", inside="AEBODSYS", at_least="5%", sort=ts.FREQUENCY)
    .title(
        "Table 14.3.1.5",
        "Adverse events by class, term and maximum severity",
        "Safety population",
    )
    .save(
        "adverse-events-severity-class.pdf",
        "adverse-events-severity-class.docx",
        "adverse-events-severity-class.rtf",
        "adverse-events-severity-class.xlsx",
    )
)
