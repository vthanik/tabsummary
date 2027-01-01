"""Use of tobacco, alcohol and caffeine

For each substance the status, and then the amount. Years of smoking include former smokers. With
`percent_of="non-missing"`, 100% is the subjects with an answer. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adsu = pd.read_csv("data/adsu.csv")
safety = ts.subject_data(
    adsl.merge(adsu), id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}
)
use = ["Never", "Former", "Current"]
amount = ["n", "mean (sd)", "median (min, max)"]
(
    safety.table(
        total=True,
        percent_of="non-missing",
        levels={"TOBACCO": use, "ALCOHOL": use, "CAFFEINE": use},
        labels={
            "TOBACCO": "Tobacco",
            "CIGDAY": "Cigarettes per day",
            "SMKYEARS": "Years of smoking",
            "ALCOHOL": "Alcohol",
            "ALCUNITS": "Units of alcohol per week",
            "CAFFEINE": "Caffeine",
            "CUPS": "Cups per day",
        },
    )
    .add_count("TOBACCO")
    .add_summary("CIGDAY", "SMKYEARS", stats=amount)
    .add_count("ALCOHOL")
    .add_summary("ALCUNITS", stats=amount)
    .add_count("CAFFEINE")
    .add_summary("CUPS", stats=amount)
    .title(
        "Table 14.1.5.2", "Use of tobacco, alcohol and caffeine", "Safety population"
    )
    .save(
        "substance-use.pdf",
        "substance-use.docx",
        "substance-use.rtf",
        "substance-use.xlsx",
    )
)
