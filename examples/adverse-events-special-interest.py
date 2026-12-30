"""Adverse events of special interest, with confidence intervals

Three levels of rows: category, system organ class and preferred term. Beside each percentage stands its
exact 95% confidence interval. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01P")

blood = adae["AEBODSYS"].str.startswith("Blood")
adae["CATEGORY"] = adae["AESI"].mask(blood, "Low blood count")

table = (
    safety.counts(
        adae,
        {
            "CATEGORY": "Category",
            "AEBODSYS": "System organ class",
            "AEDECOD": "Preferred term",
        },
        where={"CATEGORY": ["Immune-mediated", "Low blood count"]},
        top_rows={"Any event of special interest": "any"},
        across="stats",
    )
    .stats(categories=["n (%)", "percent ci"], percent_ci="exact")
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.3.1.16", "Adverse events of special interest", "Safety population"
)
report.save(
    "adverse-events-special-interest.pdf",
    "adverse-events-special-interest.docx",
    "adverse-events-special-interest.rtf",
)
