"""Exposure in a cancer trial: cycles and dose intensity

The number of cycles given as a numeric summary and in classes, the total dose, the dose for each cycle, and
the relative dose intensity: the dose given in percent of the dose planned. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adex = pd.read_csv("data/cancer_adex.csv")  # one row for each subject and cycle

# A missed cycle has the dose 0. It counts as planned, but not as given.
adex["GIVEN"] = adex["DOSE"] > 0
given = adex.groupby("USUBJID", as_index=False).agg(
    CYCLES=("GIVEN", "sum"), DOSE=("DOSE", "sum"), PLANNED=("PLANNED", "sum")
)
given["CYCLECLASS"] = given["CYCLES"]
given["PER_CYCLE"] = given["DOSE"] / given["CYCLES"]
given["INTENSITY"] = 100 * given["DOSE"] / given["PLANNED"]
given["INTCLASS"] = given["INTENSITY"]

safety = ts.subject_data(adsl.merge(given), id="USUBJID", by="TRT01P", total=True)
table = (
    safety.summary(
        {
            "CYCLES": "Number of cycles given",
            "CYCLECLASS": "Cycles given, class",
            "DOSE": "Total dose (mg)",
            "PER_CYCLE": "Dose for each cycle (mg)",
            "INTENSITY": "Relative dose intensity (%)",
            "INTCLASS": "Relative dose intensity, class",
        },
        levels={
            "CYCLECLASS": {"1 to 2": "<3", "3 to 6": ">=3, <=6", "More than 6": ">6"},
            "INTCLASS": {
                "Less than 80%": "<80",
                "80% to less than 90%": ">=80, <90",
                "90% or more": ">=90",
            },
        },
    )
    .stats(["n", "mean (sd)", "median", "min, max"])
    .precision({"DOSE": ".0f", "PER_CYCLE": ".1f", "INTENSITY": ".1f"})
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.1.8.2", "Exposure to study treatment", "Safety population"
)
report.save("exposure-cycles.pdf", "exposure-cycles.docx", "exposure-cycles.rtf")
