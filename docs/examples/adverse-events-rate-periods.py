"""Incidence rates in the controlled period and at any time

After a controlled period, many studies give the drug to all patients. The last column has all the time with the
drug, and the first two have the controlled period only. Do not compare the last column with placebo: the risk may
change with time. Each patient has a row for each column, with the days at risk in it. Our study has no extension,
so its first 84 days stand for the controlled period. The layout follows Table 8.1 of the PHUSE paper on safety
topics of interest, and Tables 23 to 28 of the FDA guide have the same rates.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adsl = adsl[adsl["TRTDURD"].notna()]  # two patients have no end date
drug = adsl["TRT01A"] != "Placebo"
controlled = adsl["TRTDURD"].clip(upper=84)
periods = pd.concat(
    [
        adsl[~drug].assign(PERIOD="Placebo, controlled period", DAYS=controlled),
        adsl[drug].assign(PERIOD="Drug, controlled period", DAYS=controlled),
        adsl[drug].assign(PERIOD="Drug, any time", DAYS=adsl["TRTDURD"]),
    ]
)
events = adae.merge(periods[["USUBJID", "PERIOD"]], on="USUBJID")
late = (events["PERIOD"] != "Drug, any time") & (events["ASTDY"] > 84)
safety = ts.subject_data(
    periods,
    id="USUBJID",
    by="PERIOD",
    where={"SAFFL": "Y"},
    levels={"PERIOD": list(periods["PERIOD"].unique())},
    labels={"AEDECOD": "Preferred term", "DAYS": "days at risk in the period"},
    crossover=True,
)
(
    safety.table(
        events[~late],
        columns="PERIOD",
        stats_in_columns=True,
        where={"TRTEMFL": "Y"},
    )
    .add_rate(
        "AEDECOD",
        count="subjects",
        time="DAYS",
        time_unit="days",
        until="ASTDY",
        per="100 years",
        stats=["n", "years", "{rate:.1f} ({rate ci:.1f})"],
        at_least="8%",
        sort="frequency",
    )
    .title(
        "Table 14.3.1.53",
        "Adverse events per 100 patient-years, controlled period and any time",
        "Safety population",
    )
    .save(
        "adverse-events-rate-periods.pdf",
        "adverse-events-rate-periods.docx",
        "adverse-events-rate-periods.rtf",
        "adverse-events-rate-periods.xlsx",
    )
)
