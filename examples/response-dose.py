"""Best overall response by dose, one page for each line of therapy

A dose-finding trial with few patients in some groups. A dose without patients keeps its column, and a response
that nobody had keeps its row. The response rate below has the exact 95% confidence interval. All pages are in
one document ("page by"). If your doses need more room, `.page(panels=2)` divides the columns between two pages.
The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/dose_adsl.csv")
patients = ts.subject_data(
    adsl,
    id="USUBJID",
    by="DOSE",
    levels={
        "DOSE": ["50 mg", "100 mg", "200 mg", "400 mg", "600 mg"],
        "LINE": ["First line", "Second line", "Third line or later"],
        "BOR": {
            "Complete response (CR)": "CR",
            "Partial response (PR)": "PR",
            "Stable disease (SD)": "SD",
            "Progressive disease (PD)": "PD",
            "Not evaluable": "NE",
        },
    },
    total=True,
)

reports = []
for line, group in patients.split_by("LINE").items():
    best = group.summary({"BOR": "Best overall response"})
    rate = group.summary(flags={"Objective response rate": {"BOR": ["CR", "PR"]}})
    rate = rate.stats(categories=["n (%)", "percent ci"], percent_ci="exact")
    table = ts.combine([best, rate]).precision(percent=".0f").stats(no_value="-")
    report = tr.Report(table).title(
        "Table 14.2.1.2",
        "Best overall response and objective response rate by line of therapy",
        "Efficacy population",
        f"Line of therapy: {line}",
    )
    report = report.footnote("Objective response rate: patients with CR or PR.")
    reports.append(report.page(page_header={"right": "Page {page} of {npages}"}))

tr.save(reports, "response-dose.pdf", "response-dose.docx", "response-dose.rtf")
