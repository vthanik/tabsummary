"""The figures that are not rebuilt yet: ``ts.plot.waterfall`` and so on.

The same words work in every figure, see ``help(ts.plot.waterfall)``. What comes back
has ``.save("figure.pdf")``, ``.numbers``, ``.notes`` and ``.axes``, the normal object
of matplotlib.
"""

from ._base import Figure
from .bland_altman import bland_altman
from .butterfly import butterfly
from .concentration import concentration
from .dose_response import dose_response
from .dots import dots
from .heatmap import heatmap
from .hys_law import hys_law
from .missing import missing
from .pairs import pairs
from .qq import qq
from .radar import radar
from .roc import roc
from .sankey import sankey
from .shift import shift
from .spider import spider
from .states import states
from .sunburst import sunburst
from .swimmer import swimmer
from .timeline import timeline
from .upset import upset
from .venn import venn
from .volcano import volcano
from .waterfall import waterfall

__all__ = [
    "Figure",
    "bland_altman",
    "butterfly",
    "concentration",
    "dose_response",
    "dots",
    "heatmap",
    "hys_law",
    "missing",
    "pairs",
    "qq",
    "radar",
    "roc",
    "sankey",
    "shift",
    "spider",
    "states",
    "sunburst",
    "swimmer",
    "timeline",
    "upset",
    "venn",
    "volcano",
    "waterfall",
]
