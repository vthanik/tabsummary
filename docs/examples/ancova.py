"""Change from baseline at week 24 (ANCOVA)

A primary endpoint of the public CDISC pilot study: a cognitive score, where a lower value is better.
The table uses the efficacy population and the planned treatment. The ANCOVA model compares the groups
after adjustment for the baseline score.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adqs = pd.read_csv("data/adqs.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)

table = (
    efficacy.over_time(
        adqs,
        {"CHG": "Change from baseline"},
        time="AVISIT",
        levels={"AVISIT": ["Week 24"]},
        labels={"BASE": "baseline score", "SITEGR1": "site group"},
    )
    .stats(["n", "mean (sd)"])
    .compare("Placebo", adjust=["BASE", "SITEGR1"])
    .p_values()
)

report = tr.Report(table).title(
    "Table 14.2.4",
    "ADAS-Cog (11): change from baseline at week 24",
    "Efficacy population",
)
report.save("ancova.pdf", "ancova.docx", "ancova.rtf")
