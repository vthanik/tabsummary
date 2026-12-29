"""All figures: ``ts.plot.survival``, ``ts.plot.waterfall`` and so on.

The same words work in every figure, see ``help(ts.plot.waterfall)``. What comes back
has ``.save("figure.pdf")``, ``.numbers``, ``.notes`` and ``.axes``, the normal object
of matplotlib.
"""

from ._base import Figure
from .bars import bars
from .bland_altman import bland_altman
from .boxplot import boxplot
from .butterfly import butterfly
from .concentration import concentration
from .cumulative_incidence import cumulative_incidence
from .dose_response import dose_response
from .dots import dots
from .ecdf import ecdf
from .flow import flow
from .forest import forest
from .hazard import hazard
from .heatmap import heatmap
from .histogram import histogram
from .hys_law import hys_law
from .lines import lines
from .means import means
from .missing import missing
from .pairs import pairs
from .profile import profile
from .qq import qq
from .radar import radar
from .roc import roc
from .sankey import sankey
from .scatter import scatter
from .shift import shift
from .spider import spider
from .states import states
from .sunburst import sunburst
from .survival import survival
from .swimmer import swimmer
from .timeline import timeline
from .upset import upset
from .venn import venn
from .volcano import volcano
from .waterfall import waterfall

__all__ = [
    "Figure",
    "bars",
    "bland_altman",
    "boxplot",
    "butterfly",
    "concentration",
    "cumulative_incidence",
    "dose_response",
    "dots",
    "ecdf",
    "flow",
    "forest",
    "hazard",
    "heatmap",
    "histogram",
    "hys_law",
    "lines",
    "means",
    "missing",
    "pairs",
    "profile",
    "qq",
    "radar",
    "roc",
    "sankey",
    "scatter",
    "shift",
    "spider",
    "states",
    "sunburst",
    "survival",
    "swimmer",
    "timeline",
    "upset",
    "venn",
    "volcano",
    "waterfall",
]
