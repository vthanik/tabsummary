"""Adverse events by class, term and maximum severity

One page for each treatment. Each patient counts once in each row, in the column of the most severe
event, so mild, moderate and severe add up to the total. `levels` adds the column for moderate or
severe. 100% is all patients of the treatment. `at_least` looks at each page alone, so the pages can
have different terms.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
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
