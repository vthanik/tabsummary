"""Best overall response by dose, one page for each line of therapy

A dose-finding trial with few patients in some groups. A dose without patients keeps its column, and a response
that nobody had keeps its row. 100% is the patients of the dose in this line of therapy. The response rate below
has the exact 95% confidence interval. If your doses need more room, `.page_breaks(column_groups=...)` divides
the columns between two pages. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/dose_adsl.csv")
doses = ["50 mg", "100 mg", "200 mg", "400 mg", "600 mg"]
patients = ts.subject_data(adsl, id="USUBJID", by="DOSE", levels={"DOSE": doses})
(
    patients.table(
        pages="LINE",
        total=True,
        levels={
            "LINE": ["First line", "Second line", "Third line or later"],
            "BOR": {
                "Complete response (CR)": "CR",
                "Partial response (PR)": "PR",
                "Stable disease (SD)": "SD",
                "Progressive disease (PD)": "PD",
                "Not evaluable": "NE",
            },
        },
        labels={"LINE": "Line of therapy", "BOR": "Best overall response"},
    )
    .add_count("BOR")
    .add_count(
        rows="Objective response rate",
        where={"BOR": ["CR", "PR"]},
        stats=["n (%)", "exact ci"],
    )
    .precision(percent=".0f")
    .replace_text({"NE": "-"})
    .add_footnote("Objective response rate: patients with CR or PR.")
    .page_header(right="Page {page} of {pages}")
    .title(
        "Table 14.2.1.2",
        "Best overall response and objective response rate by line of therapy",
        "Efficacy population",
    )
    .save(
        "response-dose.pdf",
        "response-dose.docx",
        "response-dose.rtf",
        "response-dose.xlsx",
    )
)
