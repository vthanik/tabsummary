"""Change from baseline by visit, one row for each treatment

The statistics, the difference from placebo and the p-value stand in columns. Each visit has its own
ANCOVA model with the baseline score and the site group.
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
        levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
        labels={"BASE": "baseline score", "SITEGR1": "site group"},
        across="stats",
    )
    .stats(["n", "mean", "sd", "median"])
    .compare(
        "Placebo",
        ["adjusted mean (se)", "difference (ci)"],
        adjust=["BASE", "SITEGR1"],
    )
    .p_values()
    .headings("column", groups="rows", names=["Visit", "Treatment"])
    .blank_lines()
)

report = (
    tr.Report(table)
    .title("Table 14.2.5", "ADAS-Cog (11): change from baseline", "Efficacy population")
    .page(font_size=8)
)
report.save("ancova-visits.pdf", "ancova-visits.docx", "ancova-visits.rtf")
