"""Results from another program

The results were calculated elsewhere, for example in SAS. `ts.from_numbers` does not calculate anything.
It arranges the results in a table.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

numbers = pd.DataFrame(
    {
        "quartile": ["Q1", "Median", "Q3"] * 2,
        "arm": ["Drug"] * 3 + ["Placebo"] * 3,
        "estimate": [4.1, 9.8, 17.2, 2.9, 6.4, 11.8],
        "low": [3.2, 8.1, 14.0, 2.2, 5.1, 9.9],
        "high": [5.3, 11.6, 21.5, 3.6, 7.9, 14.4],
    }
)

table = ts.from_numbers(numbers, rows="quartile", columns="arm").stats(
    "{estimate:.1f} ({low:.1f}, {high:.1f})"
)

report = tr.Report(table).title(
    "Table 18", "Time to relapse (months), with 95% confidence interval"
)
report.save("finished-numbers.pdf", "finished-numbers.docx", "finished-numbers.rtf")
