"""Names that other tools use for a part, and ours."""

from __future__ import annotations

import difflib

OURS = {
    '.axis_table("at risk")': "risk_table at_risk number_at_risk risktable",
    '.axis_table("n")': "counts n_table count_table xaxistable numbers_below",
    ".stats()": "statistics table inset stats_table results_text annotate_stats",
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
    '.group("Placebo", color="gray")': "arm strata treatment palette colors "
                                       "update_traces",
    ".add_refline(x=12)": "vline axvline vlines reference_line refline xintercept",
    ".add_refline(y=0)": "hline axhline hlines yintercept",
    ".add_shading(x=(0, 6))": "axvspan axhspan shade region span add_vrect add_hrect",
    '.add_text("...", x=6, y=50)': "annotate text annotation add_annotation",
    '.footnote("...")': "caption source note notes_below",
    '.title("...")': "suptitle set_title subtitle ggtitle labs heading",
    ".axis_lines()": "spine spines despine",
    ".border()": "box_around frame wall walls",
    ".grid()": "gridlines major_grid",
    ".layout(width=6)": "figsize size width height update_layout resize",
    ".panel_headings()": "strip facet_titles panel_titles",
    ".save(\"figure.pdf\")": "savefig write_image to_pdf write export",
    ".font(fontsize=9)": "fontsize fonts",
    ".theme(study)": "style template plot_style set_theme stylesheet",
}  # fmt: skip
_OF = {word: ours for ours, words in OURS.items() for word in words.split()}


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
