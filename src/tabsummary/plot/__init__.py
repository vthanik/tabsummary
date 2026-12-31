"""All figures: ``ts.plot.survival``, ``ts.plot.boxplot`` and so on.

Each function gives a `Figure`. Every part that you see is a method with its name:
``plot.legend("upper right")``, ``plot.x_axis(rotation=45)``. ``add_`` puts in
something new: ``plot.add_refline(x=12)``.
"""

from .bars import bars
from .bland_altman import bland_altman
from .boxplot import boxplot
from .butterfly import butterfly
from .combine import Combined, combine
from .concentration import concentration
from .cumulative_incidence import cumulative_incidence
from .dose_response import dose_response
from .dots import dots
from .ecdf import ecdf
from .figure import Figure, Theme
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
    "Combined",
    "Figure",
    "Theme",
    "bars",
    "bland_altman",
    "boxplot",
    "butterfly",
    "combine",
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
