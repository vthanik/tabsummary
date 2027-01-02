"""Names that other tools use for a part, and ours."""

from __future__ import annotations

import difflib
from collections.abc import Sequence

from .._errors import InputError, nearest

OURS = {
    '.axis_table("at risk")': "risk_table at_risk number_at_risk risktable",
    '.axis_table("n", "p-value")': "p_values p_value pvalue pvalues add_pvalue "
                              "stat_compare_means",
    '.axis_table("n")': "counts n_table count_table xaxistable numbers_below",
    '.add_comparison("p-value", reference="Placebo")': "compare p_test test tests "
                                                       "add_test",
    ".add_stats()": "stats statistics table inset stats_table results_text "
                    "annotate_stats",
    '.add_table(data, text="...")': "data_table",
    '.x_axis(label="...")': "xlabel x_label set_xlabel xlab x_title xaxis_title",
    '.y_axis(label="...")': "ylabel y_label set_ylabel ylab y_title yaxis_title",
    ".x_axis(limits=(0, 10))": "xlim set_xlim x_limits",
    ".y_axis(limits=(0, 10))": "ylim set_ylim y_limits",
    '.x_axis(scale="log")': "xscale set_xscale",
    '.y_axis(scale="log")': "yscale set_yscale",
    ".x_axis(ticks=...)": "xticks x_ticks set_xticks xaxis",
    ".y_axis(ticks=...)": "yticks y_ticks set_yticks yaxis",
    ".x2_axis()": "secondary_xaxis twiny top_axis second_x_axis",
    ".y2_axis()": "secondary_yaxis twinx right_axis second_y_axis sec_axis",
    ".tick_labels()": "xticklabels yticklabels x_tick_labels y_tick_labels tick_params",
    ".bands()": "ci ci_band confidence_band conf_int interval_band fill_between "
                "flows flow_colors links ribbons ribbon",
    ".areas()": "circles circle segments segment wedges slices sectors",
    ".fit_lines()": "regression_line trendline geom_smooth lm loess reg fit_line",
    ".lines()": "curve curves survival_curve step",
    ".medians()": "median_line surv_median_line drop_line",
    ".censored()": "censor_marks censor",
    ".outliers()": "fliers",
    ".data_labels()": "bar_label value_labels",
    ".whiskers()": "caps",
    ".bars()": "nodes node",
    '.group("Placebo", color="gray")': "arm strata treatment "
                                       "update_traces",
    '.groups(colors=["black", "gray"])': "palette colors colormap cmap "
                                         "set_palette color_cycle",
    ".add_refline(x=12)": "vline axvline vlines reference_line refline xintercept",
    ".add_refline(y=0)": "hline axhline hlines yintercept",
    ".add_shading(x=(0, 6))": "axvspan axhspan shade region span add_vrect add_hrect",
    '.add_text("...", x=6, y=50)': "annotate text annotation add_annotation",
    '.add_text("...", x=6, y=50, arrow_to=(9, 48))': "add_arrow arrow",
    '.add_text("...", loc="upper right", border=True)': "anchored_text text_box "
                                                         "textbox add_textbox",
    '.add_footnote("...")': "footnote footnotes caption source note notes_below",
    '.title("...")': "suptitle set_title subtitle ggtitle labs",
    ".axis_lines()": "spine spines despine",
    ".borders()": "border box_around frame wall walls",
    ".grid()": "gridlines major_grid",
    ".layout(width=6)": "figsize size width height update_layout resize",
    ".panel_labels()": "panel_headings strip facet_titles panel_titles",
    ".save(\"figure.pdf\")": "savefig write_image to_pdf write export",
    ".font(fontsize=9)": "fontsize fonts",
    '.theme("journal")': "style template plot_style set_theme stylesheet",
}  # fmt: skip
_OF = {word: ours for ours, words in OURS.items() for word in words.split()}


CALLS = {
    "by=": "hue group groups color colour group_by arm treatment",
    "row_groups=": "heading headings",
    "panels=": "facet facets col row panel facet_wrap",
    "binwidth=": "bins nbins breaks",
    "width_ratios=": "widths",
    "height_ratios=": "heights",
    "horizontal=True": "orientation orient coord_flip vert vertical flip",
    "correlation=": "method corr",
    "event=": "status censor cnsr",
    "parameter=": "test param paramcd",
    "times=": "at timepoints time_points landmark landmarks milestones survival_at",
    "sort_by=": "order_by",
    "sort=": "order arrange fct_reorder",
    "ascending=False": "descending decreasing",
    'levels={"ARM": {"Low": "Low", "Any": ["Low", "High"]}}': "pool pooled combine",
    "label_points=": "name names point_labels highlight label_outliers",
    "confidence=0.95": "alpha conf_level level ci_level",
}
"""Words of a call that other tools use, and ours."""
LEVEL = ("confidence", "alpha", "conf_level", "level", "ci_level")
_ASKED = {word: ours for ours, words in CALLS.items() for word in words.split()}
COMPARED = (
    "compare", "test", "tests", "reference", "ref", "control", "versus", "vs",
    "favors", "measure", "p_value",
)  # fmt: skip
"""Words that belong to a comparison."""
_CURVES = '"hazard ratio (ci)", "p-value", reference="Placebo"'
COMPARABLE = {
    **dict.fromkeys(("bars", "boxplot", "means"), '"p-value", reference="Placebo"'),
    **dict.fromkeys(("survival", "cumulative_incidence"), _CURVES),
    "dots": '"difference (ci)", reference="Placebo"',
}
"""By figure: what to write in ``.add_comparison()``."""
STRATA = (
    "Strata belong to the comparison. Write "
    '.add_comparison("hazard ratio (ci)", "p-value", reference="Placebo", '
    'strata=["stage"]) after survival(...).'
)

LYING = {
    "means": "In this figure time runs from left to right, so it is always upright.",
    "dots": "This figure is always horizontal: leave it out.",
}
"""Figures with one direction only, and why."""


COUNTED = ("hys_law", "sankey", "sunburst", "upset", "venn")
"""Figures whose labels are counts, without an own ``stats=``."""


def not_asked(
    name: str, word: str, known: Sequence[str], methods: Sequence[str]
) -> InputError:
    """Say what to write for a word that the function of this figure does not have."""
    ours = _ASKED.get(word, "")
    if word in COMPARED and name in COMPARABLE:
        says = f"Write .add_comparison({COMPARABLE[name]}) after {name}(...)."
    elif word in COMPARED and "reference" in known:
        says = (
            'Write reference="Placebo".'
            if "test" not in word
            else 'Write tests="fisher".'
        )
    elif word in LEVEL and name in ("means", "concentration"):
        says = 'The level stands in the word: stats="mean (90% ci)".'
    elif name == "survival" and word in ("strata", "stratify", "strat"):
        says = STRATA
    elif name in LYING and "horizontal" in (word, ours.partition("=")[0]):
        says = LYING[name]
    elif name == "forest" and word in ("decimals", "digits", "precision", "fmt"):
        says = 'Write .precision(estimate=".1f") after forest(...).'
    elif ours.partition("=")[0] in known:
        says = f"Write {ours}."
    elif word in ("stats", "labels") and name in COUNTED:
        says = 'For percents in the labels write .data_labels("n (%)").'
    elif word in ("size", "sizes", "s") and name in ("scatter", "volcano"):
        says = "Call the method with its name: .points(markersize=8)."
    elif (
        word in _OF
        and _OF[word][1:].partition("(")[0] in methods
        and (word not in COMPARED or name in COMPARABLE)
    ):
        says = f"Call the method with its name: {_OF[word]}."
    elif word in methods:
        says = f"Call the method with its name: .{word}(...)."
    elif word in ("ax", "fig", "axes"):
        says = "Put several figures into one with ts.plot.combine([a, b])."
    else:
        says = nearest(word, known)
    return InputError(f"{name}(): {word}= is not known. {says}")


def unknown(name: str, there: list[str]) -> AttributeError:
    """Say which method the user means. ``there``: the methods of this figure."""
    word = name.lower()
    if word in _OF:  # exactly this word is known, so it goes first
        says = f"Write {_OF[word]}."
    elif near := difflib.get_close_matches(word, there, 1, 0.75):
        says = f"Did you mean .{near[0]}()?"
    else:
        says = "plot.show(names=True) draws the figure with the names of its parts."
    return AttributeError(f"A figure has no .{name}(). {says}")
