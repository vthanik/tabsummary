"""All figures: ``ts.plot.survival``, ``ts.plot.boxplot`` and so on.

Each function gives a `Figure`. Every part that you see is a method with its name:
``plot.legend("upper right")``, ``plot.x_axis(rotation=45)``. ``add_`` puts in
something new: ``plot.add_refline(x=12)``.
"""

from typing import Any

from .bars import bars
from .boxplot import boxplot
from .cumulative_incidence import cumulative_incidence
from .ecdf import ecdf
from .figure import Figure, Theme
from .flow import flow
from .forest import forest
from .hazard import hazard
from .histogram import histogram
from .lines import lines
from .means import means
from .profile import profile
from .scatter import scatter
from .survival import survival

__all__ = [
    "Figure",
    "Theme",
    "bars",
    "boxplot",
    "cumulative_incidence",
    "ecdf",
    "flow",
    "forest",
    "hazard",
    "histogram",
    "lines",
    "means",
    "profile",
    "scatter",
    "survival",
]


def __getattr__(name: str) -> Any:
    """Figures that are not rebuilt yet."""
    from .. import _old_plot

    return getattr(_old_plot, name)
