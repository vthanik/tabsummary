"""Table 1 of a published article

Table 1 of Pollard TJ and others (2018), JAMIA Open 1(1): 26-31, https://doi.org/10.1093/jamiaopen/ooy012. It
describes 1,000 stays in an intensive care unit, with a column for the levels of a variable and one for the number of
missing values. All numbers are those of the article, which writes IQR for the two quartiles Q1 and Q3
and pounds for the weight. The data have kilograms.

`layout="tabular"` puts the levels and the statistics into a column of their own, and `.add_missing()` counts the
missing values. The article prints the statistic behind the name of the variable: "Age (years), median [Q1,Q3]".
"""

import pandas as pd

import tabsummary as ts

patients = pd.read_csv("data/intensive_care.csv")
(
    ts.table(
        patients,
        one_row_per_subject=True,
        labels={
            "Age": "Age (years)",
            "SysABP": "SysABP (mmHg)",
            "Height": "Height (cm)",
            "Weight": "Weight (kg)",
            "ICU": "ICU type",
            "death": "In-hospital mortality",
        },
        layout="tabular",
    )
    .add_count(rows="n", stats="n")
    .add_summary("Age", stats="{median:.0f} ({q1:.0f}-{q3:.0f})")
    .add_summary("SysABP", "Height", "Weight", stats="mean (sd)")
    .add_count("ICU", "death")
    .add_missing("Is null")
    .precision(mean=".2f", sd=".2f")
    .row_labels(header=["Variables", "Level or statistic"])
    .column_headers({"All subjects": "Overall"}, n=False)
    .theme("journal")
    .title("Table 1", "Patients in intensive care")
    .add_footnote(
        {"ICU": "intensive care unit", "SysABP": "systolic arterial blood pressure"}
    )
    .save(
        "table-one-article.pdf",
        "table-one-article.docx",
        "table-one-article.rtf",
        "table-one-article.xlsx",
    )
)
