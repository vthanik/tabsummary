"""Adverse events after each dose, for each subject and for each dose

The first two blocks count subjects after one dose. `Per subject` counts each subject once over both doses.
`Per dose` counts doses: the number of the dose takes the place of the subject in `id`. Each group has a
second column with the exact confidence interval. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
doses = pd.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
doses["ANY"] = doses[["SITEFL", "SYSTFL"]].max(axis=1)

how = {
    "by": "TRT01A",
    "total": True,
    "across": "stats",
    "levels": {"TRT01A": ["Vaccine", "Placebo"]},
    "flags": {
        "Any adverse event": {"ANY": "Y"},
        "Administration site event": {"SITEFL": "Y"},
        "Systemic event": {"SYSTFL": "Y"},
    },
}
subjects = {"id": "USUBJID", "out_of": adsl, "top_rows": {"Number of subjects": "n"}}
of_doses = doses.merge(adsl).drop(columns="USUBJID")

table = (
    ts.combine(
        {
            "": ts.counts(doses, within="DOSE", percent_of="DOSE", **subjects, **how),
            "Per subject": ts.counts(doses, **subjects, **how),
            "Per dose": ts.counts(
                of_doses,
                id="DOSEID",
                out_of=of_doses,
                top_rows={"Number of doses": "n"},
                **how,
            ),
        }
    )
    .stats(categories=["n (%)", "percent ci"], percent_ci="exact")
    .show_n(False)
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.3.1.13",
    "Adverse events within 7 days after each dose",
    "Vaccinated subjects",
)
report.save(
    "adverse-events-dose.pdf", "adverse-events-dose.docx", "adverse-events-dose.rtf"
)
