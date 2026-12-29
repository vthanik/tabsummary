"""Figure: Subjects on and off treatment over time

At each month, the areas show the percent of subjects who are on treatment, off treatment or dead. The
data have one row for each period of a subject: the state, its start and its end.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")

last = adtte[adtte["PARAMCD"] == "OS"].merge(adsl[["USUBJID", "TRTDURM"]])
last["AVAL"] = last["AVAL"].clip(upper=24)
stop = last["TRTDURM"].clip(upper=last["AVAL"])
dead = last[last["CNSR"] == 0]
periods = pd.concat(
    [
        last.assign(state="On treatment", start=0, end=stop),
        last.assign(state="Off treatment", start=stop, end=last["AVAL"]),
        dead.assign(state="Dead", start=dead["AVAL"], end=24),
    ]
)
periods = periods[periods["start"] < periods["end"]]

efficacy = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)
figure = efficacy.plot.states(
    periods,
    "state",
    start="start",
    end="end",
    levels={"state": ["Dead", "Off treatment", "On treatment"]},
    time_unit="months",
)

report = tr.figure(figure).title(
    "Figure 14.1.2.3", "Treatment status over time", "All randomized subjects"
)
report.save("figure-states.pdf", "figure-states.docx", "figure-states.rtf")
