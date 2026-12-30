"""Questionnaires completed

At each visit and over all visits, how many questionnaires were completed, how many were planned, and the
percentage. The last block counts subjects by their own percentage. `unit` counts questionnaires, not
subjects.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adcoa = pd.read_csv(
    "data/adcoa.csv"
)  # one row for each subject and planned questionnaire
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)

adcoa["COMPLETE"] = (adcoa["DONE"] == "Y").astype(int)
visits = [*adcoa.sort_values("AVISITN")["AVISIT"].unique(), "All visits"]
rows = pd.concat([adcoa, adcoa.assign(AVISIT="All visits")])
share = adcoa.groupby("USUBJID", as_index=False)["COMPLETE"].mean()


def percentage(complete):
    return f"{100 * complete.mean():.1f}"


table = (
    ts.combine(
        {
            "": efficacy.summary(
                rows,
                {"COMPLETE": ""},
                within="AVISIT",
                levels={"AVISIT": visits},
                unit="events",
            ).stats(["Completed: sum", "Planned: n", percentage]),
            "Subjects, by percentage completed": efficacy.counts(
                share,
                flags={
                    "Less than 50%": {"COMPLETE": "<0.5"},
                    "50% to less than 80%": {"COMPLETE": ">=0.5, <0.8"},
                    "80% or more": {"COMPLETE": ">=0.8"},
                },
            ),
        }
    )
    # The table shows no "n": the row is called "Planned".
    .texts({"n = number of events.": ""})
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.2.0.1", "Completion of the ADAS-Cog questionnaire", "Efficacy population"
)
report.save("questionnaires.pdf", "questionnaires.docx", "questionnaires.rtf")
