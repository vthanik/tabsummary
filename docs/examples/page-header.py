"""Page header, footer and page numbers

The page header and footer show the study, the page number and the date. `{page}` is the number of the page, and
`{pages}` is how many there are. The images show the pages of the PDF. Click one to open it.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        where={"TRTEMFL": "Y"},
        labels={"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    )
    .add_count(label="Any adverse event")
    .add_count("AEDECOD", inside="AEBODSYS", at_least="5%", sort="frequency")
    .page_header(left="Study ABC-123", center="Draft", right="Page {page} of {pages}")
    .page_footer(left="Program: page-header.py", right="Data of 15 Jan 2026")
    .title("Table 14.3.1.10", "Frequent adverse events", "Safety population")
    .save("page-header.pdf", "page-header.docx", "page-header.rtf", "page-header.xlsx")
)
