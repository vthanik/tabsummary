"""Figure: Waterfall, best change in tumor size

One bar for each patient. The color is the response that the doctor recorded, not the height of the
bar. The lines at +20% and -30% stand there because the code asks for them.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)

figure = efficacy.plot.waterfall(
    value="BESTCHG",
    color="BOR",
    levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]},
    y_lines={20: "+20%", -30: "-30%"},
    y_axis={"label": "Best change of the tumor size (%)"},
)

report = tr.figure(figure).title(
    "Figure 14.2.3",
    "Best change from baseline in tumor size",
    "Full analysis set",
)
report.save("figure-waterfall.pdf", "figure-waterfall.docx", "figure-waterfall.rtf")
