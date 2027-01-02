"""Looks at a finished layout: is every text whole, on the page, and alone?"""

from __future__ import annotations

from itertools import combinations
from typing import Any

import numpy as np

from tabsummary.plot._layout import Page, meets
from tabsummary.plot._measure import plain


def faults(page: Page) -> list[str]:
    """What is wrong with the texts of a page. An empty list is a good page."""
    out = []
    corners = [t.corners for t in page.texts]
    for text, box in zip(page.texts, corners, strict=True):
        low, high = box.min(axis=0), box.max(axis=0)
        if (low < -0.01).any() or (
            high > (page.width + 0.01, page.height + 0.01)
        ).any():
            out.append(f"cut at the edge: {plain(text.line)!r} ({text.part})")
    order = [(b.min(axis=0), b.max(axis=0)) for b in corners]
    for i, j in combinations(range(len(corners)), 2):
        (a, b), (c, d) = order[i], order[j]
        if (a > d).any() or (c > b).any():
            continue
        if meets(corners[i], corners[j], slack=0.6):
            one, two = page.texts[i], page.texts[j]
            out.append(
                f"{plain(one.line)!r} ({one.part}) lies on {plain(two.line)!r} "
                f"({two.part})"
            )
    out += _through(page)
    return out


def _through(page: Page) -> list[str]:
    """Texts around the plots that an axis or the plot itself would cover."""
    out = []
    for text in page.texts:
        if text.part in ("data_labels", "legend", "add_stats", "censored"):
            continue
        box = text.corners
        for plot in page.plots:
            a, b = plot.left, plot.bottom
            c, d = a + plot.wide, b + plot.high
            frame = np.array([(a, b), (c, b), (c, d), (a, d)])
            if plot.wide > 0 and meets(box, frame, slack=1.0):
                out.append(f"{plain(text.line)!r} ({text.part}) lies in a plot")
    return out


def texts(page: Page, part: str = "") -> list[Any]:
    return [plain(t.line) for t in page.texts if part in ("", t.part)]


def and_joined(groups, name, own):
    """For ``levels=``: the groups, and one more that combines some of them."""
    return {**{g: g for g in groups}, name: [*own]}


RULES = ("column_n", "with_value", "with_record", "row_total")
ORDERS = ("frequency", "events", "alphabetical", "start")


def share_of(of: Any) -> dict[str, Any]:
    """What 100 % is: a rule, or else the name of a variable."""
    return {"denominator": of} if of is None or of in RULES else {"denominator_by": of}


def ordered(by: Any) -> dict[str, Any]:
    """The order of the rows: a rule, or else a name."""
    return {"sort": by} if by is None or by in ORDERS else {"sort_by": by}
