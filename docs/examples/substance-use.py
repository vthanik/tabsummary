"""Use of tobacco, alcohol and caffeine

For each substance the status, and then the amount. Years of smoking include former smokers. `known=True`
takes the percentage of the subjects with an answer. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adsu = pd.read_csv("data/adsu.csv")
safety = ts.subject_data(
    adsl.merge(adsu), id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}, total=True
)

use = ["Never", "Former", "Current"]
table = safety.summary(
    {
        "TOBACCO": "Tobacco",
        "CIGDAY": "Cigarettes per day",
        "SMKYEARS": "Years of smoking",
        "ALCOHOL": "Alcohol",
        "ALCUNITS": "Units of alcohol per week",
        "CAFFEINE": "Caffeine",
        "CUPS": "Cups per day",
    },
    levels={"TOBACCO": use, "ALCOHOL": use, "CAFFEINE": use},
    known=True,
    missing=False,
).blank_lines()

report = tr.Report(table).title(
    "Table 14.1.5.2", "Use of tobacco, alcohol and caffeine", "Safety population"
)
report.save("substance-use.pdf", "substance-use.docx", "substance-use.rtf")
