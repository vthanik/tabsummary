"""The figures that are not rebuilt yet: ``ts.plot.radar`` and so on.

The same words work in every figure, see ``help(ts.plot.radar)``. What comes back
has ``.save("figure.pdf")``, ``.numbers``, ``.notes`` and ``.axes``, the normal object
of matplotlib.
"""

from ._base import Figure
from .bland_altman import bland_altman
from .butterfly import butterfly
from .dose_response import dose_response
from .heatmap import heatmap
from .missing import missing
from .pairs import pairs
from .qq import qq
from .radar import radar
from .roc import roc
from .sankey import sankey
from .states import states
from .sunburst import sunburst
from .timeline import timeline
from .upset import upset
from .venn import venn
from .volcano import volcano

__all__ = [
    "Figure",
    "bland_altman",
    "butterfly",
    "dose_response",
    "heatmap",
    "missing",
    "pairs",
    "qq",
    "radar",
    "roc",
    "sankey",
    "states",
    "sunburst",
    "timeline",
    "upset",
    "venn",
    "volcano",
]
