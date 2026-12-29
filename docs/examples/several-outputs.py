"""Several tables and a figure in one file

`tr.save` writes a list of reports to one file. Each report starts on a new page and keeps its own title,
and the page numbers continue. To save a single report, use `reports[0].save("table.pdf")`.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.summary(
    {"AGE": "Age (years)", "SEX": "Sex"}, levels={"SEX": {"Female": "F", "Male": "M"}}
).stats(["n", "mean (sd)", "median", "min, max"])
events = safety.counts(
    adae, {"AEDECOD": "Preferred term"}, where={"TRTEMFL": "Y"}, at_least="12%"
)
bars = safety.plot.dots(
    adae,
    "AEDECOD",
    where={"TRTEMFL": "Y"},
    levels={"TRT01A": ["Placebo", "High Dose"]},
    compare="Placebo",
    at_least="12%",
    labels={"AEDECOD": "Adverse event", "TRT01A": "treatment"},
)


def page_number(report):
    return report.page(page_header={"right": "Page {page} of {npages}"})


reports = [
    tr.Report(table).title("Table 14.1.9", "Age and sex", "Safety population"),
    tr.Report(events).title(
        "Table 14.3.1.13", "Most frequent adverse events", "Safety population"
    ),
    tr.figure(bars).title(
        "Figure 14.3.1.8", "Most frequent adverse events", "Safety population"
    ),
]
reports = [report.pipe(page_number) for report in reports]

tr.save(reports, "several-outputs.pdf", "several-outputs.docx", "several-outputs.rtf")
