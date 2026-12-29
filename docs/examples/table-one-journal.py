"""Table 1 with the look of a journal

`tr.journal` gives any table the usual look of an article: upright page, Times New Roman, three
black lines and no vertical ones. A step after it changes what your journal wants in another way.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

births = pd.read_csv("data/births.csv")

table = (
    ts.summary(
        births,
        {
            "age": "Age (years)",
            "mother_weight": "Weight before pregnancy (lb)",
            "race": "Race",
            "low_weight": "Birth weight below 2,500 g",
        },
        by="smokes",
        levels={
            "smokes": {"Smoked": "yes", "Did not smoke": "no"},
            "race": ["White", "Black", "Other"],
            "low_weight": {"Yes": "yes", "No": "no"},
        },
        total="All mothers",
    )
    .stats({"age": "mean (sd)", "mother_weight": "median [q1, q3]"})
    .precision(mean=".1f", sd=".1f", median=".0f", q1=".0f", q3=".0f")
    .p_values()
)

report = (
    tr.Report(table)
    .pipe(tr.journal)
    .title("Table 1", "Mothers who smoked during pregnancy, and others")
    .footnote("SD, standard deviation. Q1 and Q3, first and third quartile.")
)
report.save("table-one-journal.pdf", "table-one-journal.docx", "table-one-journal.rtf")
