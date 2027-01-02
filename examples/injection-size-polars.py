import polars as pl
import tabreport as tr

import tabsummary as ts

injections = pl.read_csv("data/inj_doses.csv")
events = pl.read_csv("data/inj_events.csv").join(
    injections.select("INJID", "TRT01A"), on="INJID"
)
activity = {
    "No interference": "No interference",
    "Minimal interference": "Minimal interference",
    "More than minimal interference": "Greater than minimal",
    "Unable to perform activities": "Unable to perform",
}


def events_of(name):
    return ts.subject_data(
        events,
        id="EVENTID",
        by="TRT01A",
        where={"AEDECOD": name},
        levels={"ACTIVITY": activity, "VISIBLE": {"Yes": "Y", "No": "N"}},
        labels={
            "AREA": "Largest area (cm²)",
            "AREADAYS": "Area over time (cm² x days)",
            "DURATION": "Duration (days)",
            "ACTIVITY": "Effect on activities",
            "DIAMETER": "Largest diameter (cm)",
            "VISIBLE": "Visible at any time",
        },
    )


erythema = (
    events_of("Injection site erythema")
    .table()
    .add_summary("AREA", "AREADAYS", "DURATION")
    .add_count("ACTIVITY")
    .column_headers(n_text="{n} events")
    .title(
        "Table 14.3.1.33", "Size of erythema at the injection site", "Safety population"
    )
)
nodules = (
    events_of("Injection site nodule")
    .table()
    .add_summary("DIAMETER", "DURATION")
    .add_count("VISIBLE")
    .column_headers(n_text="{n} events")
    .title(
        "Table 14.3.1.34", "Size of nodules at the injection site", "Safety population"
    )
)
tr.Report([erythema, nodules]).save(
    "injection-size.pdf",
    "injection-size.docx",
    "injection-size.rtf",
    "injection-size.xlsx",
)
