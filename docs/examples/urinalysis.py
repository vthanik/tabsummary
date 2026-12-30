"""Urinalysis: increase from baseline

Results such as Trace, 1+ and 2+ have an order. The table counts the patients whose worst result after
baseline is higher than at baseline, and shows the result they came to. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adur = pd.read_csv("data/adur.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

adur["INCREASE"] = adur["AVALC"].where(adur["AVALN"] > adur["BASEN"], "None")

results = {
    "Occult blood": ["Small", "Moderate"],
    "Protein": ["Trace", "1+", "2+"],
}
table = ts.combine(
    {
        test: safety.counts(
            adur,
            flags={
                "No change or decrease": {"INCREASE": "None"},
                "Any increase": {"INCREASE": words},
                **{f"  Increase to {word}": {"INCREASE": word} for word in words},
            },
            where={"PARAM": test},
            top_rows={"n": "n"},
            percent_of="any event",
        )
        for test, words in results.items()
    }
).blank_lines()

report = tr.Report(table).title(
    "Table 14.3.4.14",
    "Urinalysis: increase from baseline to the worst result",
    "Safety population",
)
report.save("urinalysis.pdf", "urinalysis.docx", "urinalysis.rtf")
