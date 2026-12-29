"""Page header, footer and page numbers

The page header and footer show the study, the page number and the date. `{page}` and `{npages}` are
replaced on every page. The images show the pages of the PDF. Click one to open it.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae,
    {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    where={"TRTEMFL": "Y"},
    top_rows={"Any adverse event": "any"},
    at_least="5%",
)

report = (
    tr.Report(table)
    .title("Table 14.3.1.10", "Frequent adverse events", "Safety population")
    .page(
        page_header={
            "left": "Study ABC-123",
            "center": "Draft",
            "right": "Page {page} of {npages}",
        },
        page_footer={"left": "Program: page-header.py", "right": "Data of 15 Jan 2026"},
        continuation="(continued)",
    )
)
report.save("page-header.pdf", "page-header.docx", "page-header.rtf")
