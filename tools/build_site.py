"""Build the website: ``python tools/build_site.py``, then open site/_site/index.html.

Every example and every ``python`` block of a page is run, so that the site shows
what the code really does. An error in one of them stops the build.

``python tools/build_site.py --draft`` leaves out what does not run yet, and lists it.
"""

from __future__ import annotations

import ast
import colorsys
import contextlib
import csv
import hashlib
import inspect
import io
import json
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import textwrap
import tomllib
import warnings
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from html import escape
from pathlib import Path
from typing import Any
from unittest import mock

import findable
import matplotlib
import pypdfium2
import stat_words
import tabreport as tr
from graph_layout import graph_layout, graph_names
from PIL import Image, ImageChops

import tabsummary as ts

matplotlib.use("Agg")  # Plots need no window.

ROOT = Path(__file__).parents[1]
DOCS, SITE = ROOT / "docs", ROOT / "site-new"
DONE = ROOT / "site"
"""The finished site. The old one stays until the new one is ready."""
EXAMPLES_OF = DOCS / "examples"
OUT = SITE / "pages"
DRAFT = "--draft" in sys.argv
WEB = "https://vthanik.github.io/tabsummary/examples/data/"
LONG = 40
"""A table with more rows is shown in part, with a button for the rest."""

EXAMPLES = {
    "Clinical trial": {
        "Disposition": "screening enrolment enrolment-month disposition "
        "disposition-reasons disposition-periods visits criteria deviations "
        "populations populations-treated populations-site populations-reasons "
        "questionnaires figure-flow figure-dates",
        "Demographics and baseline": "demographics frequency medical-history "
        "medications substance-use",
        "Exposure": "exposure exposure-dose exposure-cycles exposure-changes "
        "exposure-vaccine",
        "Efficacy": "response response-subgroups response-dose survival-trial "
        "survival-time-points "
        "survival-stage subgroups ancova ancova-visits intercurrent-events "
        "intercurrent-events-visits figure-survival "
        "figure-hazard figure-states figure-forest figure-waterfall figure-swimmer "
        "figure-spider figure-ecdf",
        "Adverse events": "adverse-events-overview "
        "adverse-events-overview-severe adverse-events-overview-serious "
        "serious-adverse-events adverse-events-of-interest "
        "adverse-events-special-interest adverse-events-class-term "
        "adverse-events-any-event adverse-events-rows "
        "adverse-events-descending "
        "adverse-events-subjects-events adverse-events-columns "
        "adverse-events-sex adverse-events-how-often "
        "adverse-events-severity adverse-events-severity-class "
        "adverse-events-grade adverse-events-grade-columns adverse-events-related "
        "adverse-events-difference adverse-events-men adverse-events-exposure "
        "adverse-events-exposure-grade adverse-events-event-rate "
        "adverse-events-dose dose-limiting-toxicity application-site-events "
        "adverse-events-time adverse-events-age deaths deaths-subjects "
        "figure-dots figure-radar figure-incidence figure-heatmap figure-venn "
        "figure-upset figure-timeline figure-profile",
        "Vaccine reactions": "reactions-grade reactions-any reactions-fever "
        "reactions-duration diary diary-days diary-staff",
        "Injection site": "injection-events injection-size injection-subjects "
        "injection-visits",
        "Laboratory": "lab-by-visit lab-shift lab-shift-visits lab-shift-missing "
        "lab-shift-grade lab-grade-visit lab-change-range lab-grade-increase "
        "urinalysis "
        "lab-grade lab-worsening "
        "lab-marked lab-liver liver-events liver-biopsy liver-restart "
        "liver-restart-times figure-shift figure-liver figure-with-table",
        "Vital signs and ECG": "vital-below vital-beside vital-columns "
        "vital-statistics vital-change-rows vital-listing "
        "ecg ecg-by-visit ecg-categories ecg-increase-rows ecg-findings figure-means",
        "Pharmacokinetics": "concentration-time concentration-subjects "
        "concentration-statistics concentration "
        "pk-parameters pk-cohorts dose-proportionality food-effect crossover "
        "figure-concentration figure-concentration-subjects",
        "Listings": "listing",
    },
    "Articles": {
        "Participants": "table-one table-one-journal table-one-balance every-column "
        "figure-flow-article",
        "Comparing groups": "means-groups means-letters by-outcome before-after "
        "correlations growth injuries injury-rates combined figure-scatter "
        "figure-pairs",
        "Regression": "models-beside factors-yes-no figure-odds",
        "Survival": "survival-article factors-survival figure-survival-article",
        "Agreement and diagnosis": "diagnosis figure-roc figure-agreement",
        "Reviews and existing results": "review-studies finished-numbers figure-review",
    },
    "More": {
        "Page and layout": "page-header one-page-each wide-table no-data "
        "several-outputs footnotes coloured-cells fonts-borders",
    },
}
"""The order of a study report (ICH E3), without its numbers: each company has its
own. The articles are in the order of a paper. In each section the tables come first,
then the figures."""
MENU = {
    "enrolment": "Enrollment by site",
    "enrolment-month": "Enrollment by month",
    "disposition": "Overview",
    "disposition-reasons": "Detailed reasons",
    "disposition-periods": "By study period",
    "criteria": "Criteria not met",
    "populations": "Populations",
    "populations-treated": "Populations, all treated",
    "populations-site": "Populations by site",
    "populations-reasons": "Reasons for exclusion",
    "questionnaires": "Questionnaires",
    "figure-flow": "Patient flow (CONSORT)",
    "figure-dates": "Enrollment curve",
    "demographics": "Overview",
    "frequency": "Cumulative percentages",
    "substance-use": "Tobacco, alcohol, caffeine",
    "exposure": "Overview",
    "exposure-dose": "Dose, duration, patient-years",
    "exposure-cycles": "Cycles and dose intensity",
    "exposure-changes": "Delays, reductions, missed doses",
    "exposure-vaccine": "Vaccine doses",
    "response-subgroups": "Response by subgroup",
    "response-dose": "Response by dose and line",
    "survival-time-points": "Survival at time points",
    "survival-stage": "Survival by stage",
    "subgroups": "Survival by subgroup",
    "ancova": "Change at week 24 (ANCOVA)",
    "ancova-visits": "Change by visit",
    "intercurrent-events-visits": "Intercurrent events by visit",
    "figure-hazard": "Hazard over time",
    "figure-states": "On and off treatment",
    "figure-forest": "Forest plot",
    "figure-waterfall": "Waterfall plot",
    "figure-swimmer": "Swimmer plot",
    "figure-spider": "Spider plot",
    "figure-ecdf": "Cumulative distribution",
    "adverse-events-overview": "Overview",
    "adverse-events-overview-severe": "Overview, all and severe",
    "adverse-events-overview-serious": "Overview, serious in a block",
    "serious-adverse-events": "Serious events",
    "adverse-events-of-interest": "One event of interest",
    "adverse-events-special-interest": "Events of special interest",
    "adverse-events-class-term": "By class and term",
    "adverse-events-any-event": "By class, with any event",
    "adverse-events-rows": "Subjects and events in rows",
    "adverse-events-descending": "By frequency",
    "adverse-events-subjects-events": "Patients and events",
    "adverse-events-columns": "Patients and events in columns",
    "adverse-events-sex": "By sex",
    "adverse-events-how-often": "Events per patient",
    "adverse-events-severity": "By severity",
    "adverse-events-severity-class": "By severity and class",
    "adverse-events-grade": "By grade group",
    "adverse-events-grade-columns": "By grade, in columns",
    "adverse-events-related": "By relationship to drug",
    "adverse-events-difference": "Compared with placebo",
    "adverse-events-men": "In one sex only",
    "adverse-events-exposure": "Exposure-adjusted",
    "adverse-events-exposure-grade": "Exposure-adjusted, by grade",
    "adverse-events-event-rate": "Per 100 patient-years",
    "adverse-events-dose": "After each dose",
    "application-site-events": "Application site events",
    "adverse-events-time": "By time on treatment",
    "adverse-events-age": "By age group",
    "deaths-subjects": "Deaths, with a list",
    "figure-dots": "Dot plot",
    "figure-radar": "Radar plot",
    "figure-incidence": "Time to discontinuation",
    "figure-heatmap": "Heat map",
    "figure-venn": "Venn diagram",
    "figure-upset": "UpSet plot",
    "figure-timeline": "Timeline of one patient",
    "reactions-grade": "By highest grade",
    "reactions-any": "Any reaction",
    "reactions-fever": "Fever",
    "reactions-duration": "Duration",
    "diary": "Diary cards",
    "diary-days": "Diary entries on each day",
    "diary-staff": "Diary entries by the staff",
    "injection-events": "Injections and events",
    "injection-size": "Size and effect",
    "injection-subjects": "Each subject",
    "injection-visits": "By visit",
    "lab-by-visit": "By visit",
    "lab-shift": "Shift from baseline",
    "lab-shift-visits": "Shift at each visit",
    "lab-shift-missing": "Shift with missing values",
    "lab-shift-grade": "Shift to the worst grade",
    "lab-grade-visit": "Grade at each visit",
    "lab-change-range": "Change to low or high",
    "lab-grade-increase": "Increase of the grade",
    "urinalysis": "Urinalysis",
    "lab-grade": "Worst grade",
    "lab-worsening": "Worse than at baseline",
    "lab-marked": "Marked abnormalities",
    "liver-restart": "Restart after a liver event",
    "liver-restart-times": "Times around a restart",
    "figure-shift": "Baseline and highest value",
    "figure-liver": "Hy's law plot",
    "figure-with-table": "Figure and table on a page",
    "vital-below": "Change below the value",
    "vital-beside": "Change beside the value",
    "vital-columns": "One column per statistic",
    "vital-statistics": "Treatments below each other",
    "vital-change-rows": "Categories of the change",
    "vital-listing": "Labels in separate columns",
    "ecg": "QTc above the limits",
    "ecg-by-visit": "ECG by visit",
    "ecg-categories": "ECG categories",
    "ecg-increase-rows": "ECG increase, in rows",
    "figure-means": "Mean change by visit",
    "concentration-time": "Concentration by time",
    "concentration-subjects": "Concentration, each subject",
    "concentration-statistics": "Concentration, all statistics",
    "concentration": "Parameters",
    "pk-parameters": "Parameters, all statistics",
    "pk-cohorts": "Parameters, groups compared",
    "food-effect": "Food effect",
    "crossover": "Crossover trial",
    "figure-concentration": "Concentration curve",
    "figure-concentration-subjects": "Curve of each subject",
    "listing": "Adverse events",
    "table-one-journal": "Table 1, journal layout",
    "table-one-balance": "Balance of the groups",
    "figure-flow-article": "Flow of the participants",
    "means-groups": "Means (mean ± SD)",
    "means-letters": "Letters for differences",
    "by-outcome": "With and without the outcome",
    "injury-rates": "Injury rates",
    "combined": "Several parts in one table",
    "figure-scatter": "Scatter plot",
    "figure-pairs": "Scatter plots in a grid",
    "models-beside": "Models side by side",
    "factors-yes-no": "Logistic model",
    "figure-odds": "Odds ratio plot",
    "survival-article": "By sex",
    "factors-survival": "Cox model",
    "figure-survival-article": "Curves of two groups",
    "figure-roc": "ROC curves",
    "figure-agreement": "Bland-Altman plot",
    "finished-numbers": "Numbers from another program",
    "figure-review": "Forest plot of a review",
    "page-header": "Page header and footer",
    "one-page-each": "One page for each value",
    "wide-table": "A wide table",
    "several-outputs": "Several outputs in one file",
}
"""Short names for the menu, which stand below the name of their group: "By severity"
below "Adverse events". An example that is not here has its title in the menu."""
REFERENCE = {
    "Tables": {
        "making": (
            "Create a table",
            "One function for each type of table. If you create several tables of the "
            "same study, start with `subject_data`.",
            "subject_data describe summary counts over_time survival crosstab "
            "correlations model listing combine from_numbers",
        ),
        "model_options": (
            "Options of a model",
            "",
            "logistic cox linear mmrm ordinal poisson negative_binomial",
        ),
        "cells": (
            "Change a table",
            "Methods of a table. They set its statistics, decimals and labels. Each "
            "returns a new table, so you can chain them.",
            "stats precision headings show_n texts abbreviations blank_lines pipe",
        ),
        "comparing": (
            "Compare groups",
            "Methods of a table that add differences, ratios and p-values, for all "
            "subjects or for subgroups.",
            "compare p_values subgroups",
        ),
        "using": (
            "Use the results",
            "How to print, save and export a table, how to get the numbers behind it, "
            "and what the errors mean.",
            "results errors",
        ),
    },
    "Figures": {
        "plot/time-to-event": (
            "Time to event",
            "Curves of the time to an event, such as death or progression.",
            "survival cumulative_incidence hazard",
        ),
        "plot/effects": (
            "Effects",
            "Differences and ratios between groups.",
            "forest dots volcano butterfly",
        ),
        "plot/tumor": (
            "Cancer trials",
            "Tumor size, response and time on treatment of each subject.",
            "waterfall swimmer spider",
        ),
        "plot/over-time": (
            "Over time",
            "Values at each visit, for groups or for single subjects.",
            "means lines concentration states",
        ),
        "plot/counts": (
            "Counts and distributions",
            "Frequencies of categories, distributions of numbers, and missing values.",
            "bars radar histogram boxplot ecdf heatmap missing",
        ),
        "plot/two-numbers": (
            "Two numeric columns",
            "Relations between two columns, and diagnostic plots.",
            "scatter pairs bland_altman dose_response roc qq",
        ),
        "plot/laboratory": (
            "Laboratory",
            "Laboratory values with their normal limits.",
            "shift hys_law",
        ),
        "plot/one-patient": (
            "One subject",
            "All data of a single subject over time.",
            "timeline profile",
        ),
        "plot/flow-and-sets": (
            "Flow and sets",
            "Numbers of subjects in the stages of a trial, and overlaps of categories.",
            "flow sankey sunburst venn upset",
        ),
    },
}
"""The groups of the API reference: first the tables, then the figures."""
AS_PAGES = (
    "page-header",
    "one-page-each",
    "wide-table",
    "several-outputs",
    "figure-with-table",
)
"""Examples about the paper: a page header and a new page are only in the files."""
KINDS = {"pdf": "PDF", "docx": "Word", "rtf": "RTF", "py": "Python"}


# ---- what the package makes -------------------------------------------------


class Made(dict[str, str]):
    """Finished HTML, by the word that stands for it in the Markdown.

    The tables are put in after the site is made, so nothing reads or changes them.
    """

    def put(self, html: str, stem: str) -> str:
        word = f"MADE-{stem}-{len(self)}-END"
        self[word] = html
        return word


PAGE, WIDE_PAGE = 710, 950
"""Room for a table in pixels: beside the list of the headings, and on a page without
it, such as an example or a guide that starts with ``hide: [toc]``."""


def shown(value: Any, room: int = PAGE) -> str:
    """HTML of what a block of code ends with."""
    if isinstance(value, ts.stat.Answer | list):
        return text(repr(value))
    if type(value).__name__ == "Figure" and hasattr(value, "__tabreport__"):
        return picture(value)
    if isinstance(value, tr.Report):
        return table(value, room)
    if isinstance(value, ts.Result):
        # The site makes a wide table smaller, so the paper must not limit it.
        return table(tr.Report(value).page(margins=0.25), room)
    kind = type(value).__module__.split(".")[0]
    if kind == "great_tables":
        return table(tr.Report(value), room)
    if kind in ("pandas", "polars") and hasattr(value, "columns"):
        return table(tr.Report(_as_text(value)).page(margins=0.25), room)
    return text(value if isinstance(value, str) else repr(value))


def text(words: str) -> str:
    wide = " wide" * (max(map(len, words.splitlines()), default=0) > 83)
    return f'<pre class="says{wide}">{escape(words.rstrip())}</pre>'


def _as_text(frame: Any) -> Any:
    """A data frame as it is printed: numbers with at most six digits."""
    import pandas as pd

    frame = frame if isinstance(frame, pd.DataFrame) else frame.to_pandas()

    def one(value: Any) -> str:
        if value is None or value is pd.NA or value != value:
            return ""
        return f"{value:.6g}" if isinstance(value, float) else str(value)

    return pd.DataFrame({str(c): [one(v) for v in frame[c]] for c in frame.columns})


def table(report: tr.Report, room: int = PAGE) -> str:
    """The table as it is, on the background of the site.

    A table that is wider than ``room`` gets smaller letters, so that no cell is broken
    into two lines.
    """
    if report._figure is not None:
        return f'<div class="made">{report._repr_html_()}</div>'
    html = str(report.view(rows="all")._repr_html_()).replace(
        "background:#FFFFFF;color:#000000;", ""
    )
    html = html.replace('style="color:#000000;padding', 'style="padding')
    html = re.sub(r"([\w-]+):([^;\"]*?)(#[0-9A-F]{6})", _night, html)
    # Without a class, the site puts a table in a box of its own, with a scrollbar.
    html = html.replace("<table ", '<table class="is-made" ')
    inches = [
        sum(map(float, re.findall(r'<col style="width:([\d.]+)in"', one)))
        for one in re.findall(r"<colgroup>.*?</colgroup>", html)
    ]
    fit = max(0.66, min(1.0, room / (96 * max(inches, default=0) + 10)))
    small = f' style="zoom:{fit:.2f}"' if fit < 1 else ""
    if small:  # A line thinner than one pixel can disappear: it keeps its thickness.
        html = re.sub(
            r"([\d.]+)pt (?=solid|double|dashed|dotted)",
            lambda line: f"{float(line[1]) / fit:.3f}pt ",
            html,
        )
    html = f'<div class="made"><div{small}>{html}</div></div>'
    return part(html, "rows") if html.count("<tr") > LONG else html


def picture(figure: Any) -> str:
    """The pages of a figure, as drawings that stay sharp."""
    out = []
    if isinstance(figure, ts.plot.Figure):  # Its notes are part of the drawing.
        for one in figure._pages():
            wide = one._layout_of().width * 96 / 72
            out.append(_as_image(one._bytes("svg").decode("utf-8"), wide, one))
        return "".join(out)
    for page in figure.pages:
        dots = io.BytesIO()
        page.savefig(dots, format="svg", facecolor="white")
        svg = dots.getvalue().decode("utf-8")
        wide = float(page.get_size_inches()[0]) * 96
        out.append(_as_image(svg, wide, figure))
    notes = "<br>".join(escape(note) for note in figure.notes)
    return "".join(out) + (f'<p class="under">{notes}</p>' if notes else "")


def _as_image(svg: str, wide: float, figure: Any) -> str:
    import base64

    code = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    alt = escape(str(getattr(figure, "alt", "") or "The figure"))
    return (
        f'<img class="sheet" src="data:image/svg+xml;base64,{code}" alt="{alt}" '
        f'width="{wide:.0f}">'
    )


def _night(found: re.Match[str]) -> str:
    """A colour with a second one for the dark site: dark cells with light text."""
    name, before, color = found.groups()
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    hue, light, much = colorsys.rgb_to_hls(r, g, b)
    if name.startswith("background"):
        light, much = 0.2 + (1 - light) * 0.25, much * 0.6
    elif name == "color":
        light = 0.95 if light > 0.75 else 0.92 - light * 0.4
    else:
        light = 0.92 - light * 0.74
    dark = "".join(
        f"{round(x * 255):02X}" for x in colorsys.hls_to_rgb(hue, light, much)
    )
    return f"{name}:{before}light-dark({color},#{dark})"


def part(html: str, what: str) -> str:
    """The top of something long, with a button for the rest."""
    key = f"all-{what}-{len(html)}"
    return (
        f'<div class="long" markdown><input type="checkbox" id="{key}">\n\n{html}'
        f'\n\n<label for="{key}">Show all {what}</label></div>'
    )


def small_pages(name: str, into: Path) -> str:
    """All pages of a file beside each other. A click opens the PDF at that page."""
    out = []
    pdf = pypdfium2.PdfDocument(into / f"{name}.pdf")
    for number, page in enumerate(pdf, 1):
        dots = page.render(scale=1.2).to_pil().convert("RGB")
        dots.save(into / f"{name}-page-{number}.png", optimize=True)
        out.append(
            f'<a href="{name}.pdf#page={number}"><img src="{name}-page-{number}.png" '
            f'alt="Page {number} of {len(pdf)}" width="{dots.width}" '
            f'height="{dots.height}" loading="lazy"></a>'
        )
    return f'<div class="pages">{"".join(out)}</div>'


def sheets(report: tr.Report, stem: Path) -> str:
    """The first three pages of the file, without their empty edges."""
    paper = io.BytesIO()
    report.save(paper, format="pdf")
    pdf, out = pypdfium2.PdfDocument(paper.getvalue()), []
    for number in range(1, min(len(pdf), 3) + 1):
        page = pdf[number - 1].render(scale=2.2).to_pil().convert("RGB")
        blank = Image.new("RGB", page.size, "white")
        left, top, right, low = ImageChops.difference(page, blank).getbbox()
        # The same on both sides, so that a table in the center stays there.
        edge = max(0, min(left, page.width - right) - 9)
        page = page.crop((edge, max(0, top - 9), page.width - edge, low + 9))
        page.save(f"{stem}-{number}.png", optimize=True)
        # As large as on paper: 2.2 dots for a point, and 96 pixels for an inch.
        out.append(
            f'<img class="sheet" src="{stem.name}-{number}.png" '
            f'alt="Page {number} of {len(pdf)}" '
            f'width="{round(page.width / 2.2 * 96 / 72)}">'
        )
    return "".join(out)


# ---- examples ---------------------------------------------------------------


def example(name: str) -> tuple[str, list[list[str]], str, Made] | str:
    """Run one file, and write its page. Gives title, outputs, warnings and HTML."""
    source = EXAMPLES_OF / f"{name}.py"
    code = source.read_text("utf-8")
    title, _, words = (ast.get_docstring(ast.parse(code)) or "").partition("\n\n")
    code = code.split('"""', 2)[2].strip()
    into, made = OUT / "examples", Made()
    saved: list[tr.Report] = []
    save, save_all = tr.Report.save, tr.save

    def keep(self: tr.Report, *files: str) -> tr.Report:
        saved.append(self)
        return save(self, *files)

    def keep_all(reports: list[tr.Report], *files: str) -> None:
        saved.extend(reports)
        save_all(reports, *files)

    with contextlib.chdir(into), warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        try:
            with (
                mock.patch.object(tr.Report, "save", keep),
                mock.patch.object(tr, "save", keep_all),
            ):
                all_of_it = runpy.run_path(str(source), run_name=name)
        except Exception as error:
            if DRAFT:
                return f"{name}: {type(error).__name__}: {error}"
            raise
    told = [str(w.message) for w in seen]
    plot = saved[0]._figure is not None
    shutil.copy(source, into)
    links = "".join(
        f'<a href="{name}.{kind}" download>{label}</a>\n'
        for kind, label in KINDS.items()
    )
    links += "".join(
        f'<a href="data/{file}" download>{file}</a>\n'
        for file in dict.fromkeys(re.findall(r"data/([\w.]+)", code))
    )
    links = made.put(
        f'<p class="files">Download it as {links}</p>',
        f"files-{name}",
    )
    if name in AS_PAGES:
        show = small_pages(name, into)
    elif plot:
        show = shown(all_of_it["figure"])
    else:
        show = table(saved[0], WIDE_PAGE)
    parts = [
        f"---\nhide: [toc]\nicon: {icon(name, title)}\n---\n\n# {title}",
        words,
        f"```python\n{code}\n```",
        made.put(show, f"examples-{name}"),
        links,
    ]
    if simple := _simple(name):
        parts[2] = _tab("Simple", *simple) + "\n\n" + _tab(
            "Short", "The same tables, with what repeats written once.", parts[2]
        )
    (into / f"{name}.md").write_text("\n\n".join(parts), "utf-8")
    rows = [_row(name, title, report) for report in saved]
    rows = [row for i, row in enumerate(rows) if row[0] not in [r[0] for r in rows[:i]]]
    return title, rows, "; ".join(told), made


def _simple(name: str) -> list[str]:
    """The same table without loops, if there is a program for it in ``simple/``.

    Gives the words and the program.
    """
    file = EXAMPLES_OF / f"simple/{name}.py"
    if not file.exists():
        return []
    code = file.read_text("utf-8")
    words = ast.get_docstring(ast.parse(code)) or "The same table, step by step."
    if code.startswith('"""'):
        code = code.split('"""', 2)[2]
    return [words, f"```python\n{code.strip()}\n```"]


def _tab(name: str, *parts: str) -> str:
    """One of several tabs beside each other."""
    return f'=== "{name}"\n\n' + textwrap.indent("\n\n".join(parts), "    ")


def _plain(words: str) -> str:
    """Text of a program, as it is, in Markdown."""
    return re.sub(r"([\\`*_{}\[\]<>#~^$|])", r"\\\1", words)


def _row(name: str, title: str, report: tr.Report) -> list[str]:
    """A line of the list of outputs: title, kind, population. The number of the table
    is left out, because each company numbers in its own way."""
    first, *more = [*report._says.titles, ""]
    kind = re.match(r"(Table|Figure|Listing) \d", first)
    if not kind:
        return [f"[{title}]({name}.md)", "Table", ""]
    says = [_plain(str(line)) for line in more if line]
    return [f"[{says[0]}]({name}.md)", kind[1], says[1] if len(says) > 1 else ""]


OPTIONS = REFERENCE["Tables"]["model_options"][2].split()
"""The functions with the options of a model. They stand on one page."""

STATISTICS = {
    "Descriptive statistics": "n missing mean median mode smallest largest total "
    "value_range q1 q3 quantile iqr sd variance se cv mad trimmed_mean skewness "
    "kurtosis geometric_mean geometric_sd geometric_se geometric_cv describe "
    "frequencies",
    "Means": "t_test mean_ci median_ci sd_ci geometric_mean_ci geometric_mean_ratio "
    "anova welch_anova equal_variances effect_size standardized_difference normality",
    "Rank tests": "wilcoxon signed_rank sign_test hodges_lehmann kruskal_wallis "
    "van_der_waerden median_test jonckheere friedman ks_test ansari_bradley mood_test",
    "Percentages": "proportion binomial_test risk_difference risk_ratio odds_ratio "
    "beta_posterior number_needed chi_square fisher barnard boschloo cochran_armitage "
    "goodness_of_fit mcnemar bowker cochran_q standardized_difference_shares",
    "Stratified analyses": "cmh common_risk_difference common_risk_ratio "
    "common_odds_ratio stratified_proportion breslow_day zelen gail_simon "
    "mantel_fleiss van_elteren",
    "Event rates": "rate rate_difference rate_ratio stratified_rate_ratio "
    "poisson_test time_at_risk",
    "Survival": "kaplan_meier life_table log_rank log_rank_one_sample hazard_ratio "
    "survival_difference survival_quantile_difference rmst proportional_hazards "
    "follow_up mean_events recurrent_ratio win_ratio cumulative_incidence "
    "gray_test fine_gray",
    "Models": "linear logistic ordinal poisson negative_binomial cox mmrm crossover "
    "emax pool_imputations",
    "Multiple comparisons": "adjust_p dunnett tukey",
    "Correlation and agreement": "correlation association kappa icc bland_altman",
    "Diagnostic tests": "diagnostic roc compare_roc",
    "Curves": "cumulative normal_plot smooth",
    "Surveys": "survey_design survey_mean survey_total survey_sd survey_quantile "
    "survey_proportion survey_risk_difference survey_t_test survey_anova "
    "survey_chi_square survey_rank_test",
    "Search": "find",
}
"""The functions of ``ts.stat``, by subject."""


def outputs(made: dict[str, Any]) -> str:
    """All examples, as the list of outputs in an analysis plan."""
    out = []
    for part_, groups in EXAMPLES.items():
        out.append(f"## {part_}")
        for group, names in groups.items():
            rows = [row for n in names.split() if n in made for row in made[n][1]]
            out.append(f'### {group}\n\n<div class="outputs" markdown>\n')
            head = "| Title | Kind | Population |\n|---|---|---|"
            if part_ == "Articles":  # They have no analysis sets.
                head = "| Title | Kind | |\n|---|---|---|"
            out.append(head + "".join(f"\n| {' | '.join(row)} |" for row in rows))
            out.append("</div>")
    return "\n\n".join(out)


def short(name: str, title: str) -> str:
    """The name of an example in the menu."""
    return MENU.get(name, title.removeprefix("Figure: "))


def icon(name: str, title: str) -> str:
    """The letter before that name: T for a table, F for a figure, L for a listing."""
    letter = "l" if name.startswith("listing") else "t"
    return f"lucide/square-letter-{'f' if title.startswith('Figure: ') else letter}"


def menu(made: dict[str, Any]) -> str:
    """The examples, and the reference with a page that opens each group."""
    out = ["  - Examples:\n"]
    for part_, groups in EXAMPLES.items():
        out.append(f"      - {part_}:\n")
        if len(out) == 2:
            out.append("          - examples/index.md\n")
        for group, names in groups.items():
            out.append(f'          - "{group}":\n')
            for n in names.split():
                if n in made:
                    said = short(n, made[n][0])
                    out.append(f'              - "{said}": examples/{n}.md\n')
    out.append("  - API reference:\n")
    for part_, groups in REFERENCE.items():
        first = "index.md" if part_ == "Tables" else "plot/index.md"
        out.append(f"      - {part_}:\n          - reference/{first}\n")
        if part_ == "Figures":
            out.append("          - reference/plot/old.md\n")
        for file, (group, _, names) in groups.items():
            if file in SINGLE:
                out.append(f"          - reference/{file}.md\n")
                continue
            out.append(f"          - {group}:\n")
            out.append(f"              - reference/{file}/index.md\n")
            for name in names.split():
                link = f"reference/{Path(file).parent / name}.md"
                label = _called(name, part_ == "Figures")
                out.append(f'              - "{label}": {link}\n')
    out.append("      - Change a figure:\n          - reference/figure.md\n")
    out += [f"          - reference/figure/{slug(g)}.md\n" for g in METHODS]
    out.append("      - Single statistics:\n          - reference/stat.md\n")
    some = [f"reference/stat/{slug(g)}.md" for g in STATISTICS if g != "Search"]
    out += [f"          - {one}\n" for one in (*some, "guide/names.md")]
    out.append("      - Releases:\n          - changelog.md\n")
    return "".join(out)


# ---- the pages that open the reference ----------------------------------------


def _called(name: str, drawn: bool = False) -> str:
    """``summary`` for a function, ``Result.stats`` for a step, ``plot.survival`` for a
    figure: the path without the name of the package, which only the title has."""
    if name in _PAGES:
        return _PAGES[name][0]
    if drawn:
        return f"plot.{name}"
    return name if hasattr(ts, name) else f"Result.{name}"


_PAGES = {
    "results": ("Result", "Show, export and read a table."),
    "errors": ("InputError", "Errors and warnings of the package."),
}
"""Pages of the reference that are not about one function."""
SINGLE = ("model_options",)
"""Groups whose functions stand together on one page, which `DOCS` has."""


def _first(name: str, drawn: bool = False) -> str:
    """The first sentence of what a function says about itself."""
    if name in _PAGES:
        return _PAGES[name][1]
    home = ts.plot if drawn else ts if hasattr(ts, name) else ts.Result
    says = inspect.getdoc(getattr(home, name)) or ""
    says = " ".join(says.split("\n\n")[0].split())
    return re.split(r"(?<=[.?]) ", says)[0].replace("``", "`")


def reference() -> dict[str, str]:
    """A box for each group on the first page of the tables and of the figures, and a
    page for each group."""
    pages = {}
    for part_, groups in REFERENCE.items():
        drawn = part_ == "Figures"
        boxes = []
        for file, (group, about, names) in groups.items():
            box = file.removeprefix("plot/")
            if file in SINGLE:
                boxes.append(f"- [{group}]({file}.md)\n")
                for name in names.split():
                    boxes.append(f"    - [`{name}`]({file}.md#{name})\n")
                continue
            boxes.append(f"- [{group}]({box}/index.md)\n")
            rows = ""
            for name in names.split():
                boxes.append(f"    - [`{_called(name, drawn)}`]({name}.md)\n")
                rows += f"| [`{_called(name, drawn)}`](../{name}.md) "
                rows += f"| {_first(name, drawn)} |\n"
            pages[f"{file}/index"] = (
                f"# {group}\n\n{about}\n\n"
                '<div class="functions" markdown>\n\n| Name | What it does |\n'
                "|---|---|\n"
                f"{rows}\n</div>\n"
            )
        if not drawn:
            boxes.append("- [Single statistics](stat.md)\n")
            for group in STATISTICS:
                if group != "Search":
                    boxes.append(f"    - [{group}](stat/{slug(group)}.md)\n")
        inside = "".join(boxes)
        pages["plot/index" if drawn else "index"] = (
            f'<div class="boxes" markdown>\n\n{inside}\n</div>'
        )
    return pages


# ---- pages with code --------------------------------------------------------

_BLOCK = re.compile(
    r"^( *)```(?:python|\{\.python ([^}]*)\})\n(.*?)^\1```\n", re.M | re.S
)


def page(path: Path) -> tuple[Made, list[str]]:
    """Run the blocks of one page in order, and put what they make below them.

    ``.error`` shows the message of an error, ``.quiet`` only what the code makes,
    ``.pages`` the pages of the file, and ``.skip`` is not run.
    """
    text_ = (DOCS / path).read_text("utf-8")
    stem = str(path.with_suffix("")).replace("/", "-")
    made, late = Made(), []
    room = WIDE_PAGE if text_.startswith("---\nhide: [toc]") else PAGE

    def write(code: str, space: str, marks: str, value: Any, told: str) -> str:
        lines = re.search(r'hl_lines="[^"]*"', marks)
        out = [f"```python {lines[0] if lines else ''}\n{code}```"]
        if ".quiet" in marks:
            out = []
        if told:
            out.append(made.put(text(told), stem))
        if ".pages" in marks:
            file = OUT / path.parent / f"{path.stem}-{len(made)}"
            out.append(made.put(sheets(value, file), stem))
        elif value is not None:
            out.append(made.put(shown(value, room), stem))
        return textwrap.indent("\n\n".join(out), space) + "\n"

    said: dict[str, object] = {"__name__": path.stem}

    def run(found: re.Match[str]) -> str:
        try:
            return write(*run_block(found, said, f"{path}, block {len(made) + 1}"))
        except Exception as error:
            if not DRAFT:
                raise
            late.append(f"{path}: {type(error).__name__}: {str(error)[:150]}")
            return ""

    with working_folder(), warnings.catch_warnings():
        warnings.simplefilter("error")
        text_ = _BLOCK.sub(run, text_)
    if path.parts[0] == "reference":
        text_ = _PARAMETERS.sub("", text_)  # They stand below the call.
        # So does the text before it.
        text_ = re.sub(r"\A.*?(?=\{\{signature\}\})", "", text_, flags=re.S)
    names = "|".join(LISTS)
    text_ = re.sub(rf"\{{\{{({names})\}}\}}", lambda m: LISTS[m[1]](path), text_)
    text_ = re.sub(r"\{\{stat (\w+)\}\}", lambda m: statistic(m[1]), text_)
    text_ = re.sub(r"\{\{method (\w+)\}\}", lambda m: method(m[1]), text_)
    (OUT / path).write_text(text_, "utf-8")
    return made, late


@contextlib.contextmanager
def working_folder() -> Any:
    """An empty folder with ``data/`` in it, as a reader has it."""
    with tempfile.TemporaryDirectory() as folder:
        shutil.copytree(EXAMPLES_OF / "data", Path(folder) / "data")
        with contextlib.chdir(folder):
            yield


def run_block(
    found: re.Match[str], said: dict[str, object], where: str
) -> tuple[str, str, str, Any, str]:
    """Run one block. Gives its code, its place, its marks, its value and its words."""
    space, marks = found[1], found[2] or ""
    code = textwrap.dedent(found[3])
    if ".skip" in marks:
        return code, space, marks, None, ""
    try:
        # The files of the website are those in ``data/``.
        value, printed = _run(code.replace(WEB, "data/"), said, where)
        if ".error" in marks and isinstance(value, ts.plot.Figure):
            value._bytes("svg")  # Some errors come when a figure is drawn.
    except (ts.SummaryError, KeyError, AttributeError) as error:
        if ".error" not in marks:
            raise
        words = error.args[0] if isinstance(error, KeyError) else error
        return code, space, marks, None, f"{type(error).__name__}: {words}\n"
    if ".error" in marks:
        raise RuntimeError(f"{where} gives no error")
    return code, space, marks, value, printed


def _run(code: str, said: dict[str, object], where: str) -> tuple[object, str]:
    """The value of the last line, and what was printed."""
    tree = ast.parse(code)
    last = tree.body.pop() if isinstance(tree.body[-1], ast.Expr) else None
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        exec(compile(tree, where, "exec"), said)
        value = None
        if isinstance(last, ast.Expr):
            value = eval(compile(ast.Expression(last.value), where, "eval"), said)
    return value, printed.getvalue()


# ---- lists that the package itself knows -------------------------------------

_KINDS = (
    ("IntoDataFrame", "`DataFrame`"),
    (r"Literal\[False\]", "`False`"),
    ("Mapping", "`dict`"),
    ("Sequence", "`list`"),
    ("Callable", "function"),
    ("tuple", "`tuple`"),
    ("Kind", "result of a function such as `ts.logistic()`"),
    ("Mmrm", "`ts.mmrm()`"),
    ("FittedModel", "fitted model"),
    ("Any", "any value"),
    ("Loc|Linestyle", "`str`"),
)
"""A type of the code, and the word for it in the list of the parameters.

The call above the list has the exact types, as a type checker reads them. The list
says what you write: ``dict`` and not ``Mapping``. These are the names that Python
itself uses, so they are the same in an error message and in other documentation.
"""


def kind(said: str, needed: bool) -> str:
    """``str or list[str]``, from the type of a parameter."""
    if not needed:  # The default says it already.
        said = said.replace(" | None", "")
    words = []
    for one in _split(said):
        if one.startswith("Literal[") and one != "Literal[False]":
            words += [f"`{json.dumps(word)}`" for word in ast.literal_eval(one[7:])]
            continue
        words.append(next((w for pattern, w in _KINDS if re.match(pattern, one)), ""))
        words[-1] = words[-1] or f"`{one}`"
        if found := re.fullmatch(r"Sequence\[(str|int|float)\]", one):
            words[-1] = f"`list[{found[1]}]`"
    *some, last = dict.fromkeys(words)
    return f"{', '.join(some)} or {last}" if some else last


def _split(said: str) -> list[str]:
    """``A | B[C | D]`` as ``A`` and ``B[C | D]``."""
    out, deep = [""], 0
    for one in said:
        deep += (one == "[") - (one == "]")
        if one == "|" and not deep:
            out.append("")
        else:
            out[-1] += one
    return [one.strip() for one in out]


def call(path: str, what: Any, code: str = "") -> str:
    """How a function is called, with the types and defaults that it really has."""
    if isinstance(what, property):
        back = _types(inspect.signature(what.fget).return_annotation)
        return _call(path, None, back, code)
    here = inspect.signature(what)
    rows, named = [], False
    for key, one in here.parameters.items():
        if key == "self":
            continue
        star = {one.VAR_POSITIONAL: "*", one.VAR_KEYWORD: "**"}.get(one.kind, "")
        if one.kind is one.KEYWORD_ONLY and not named:
            rows.append("<span>*,</span>")  # From here on, each one needs its name.
        named = named or one.kind in (one.KEYWORD_ONLY, one.VAR_POSITIONAL)
        row = f"{star}<b>{key}</b>"
        if one.annotation is not one.empty:
            row += f": <i>{_types(one.annotation)}</i>"
        if one.default is not one.empty:
            text = repr(one.default)
            text = json.dumps(one.default) if isinstance(one.default, str) else text
            row += f" = {escape(text, quote=False)}"
        rows.append(f"<span>{row},</span>")
    back = "" if inspect.isclass(what) else _types(here.return_annotation)
    return _call(path, rows, back, code)


def _call(path: str, rows: list[str] | None, back: str, code: str) -> str:
    before, _, name = path.rpartition(".")
    line = f"{before}{'.' * bool(before)}<strong>{name}</strong>"
    if rows is not None:
        line += f"({''.join(rows)})" if rows else "()"
    if back:
        line += f" \u2192 <i>{back}</i>"
    if code:
        line += f'<a class="source" href="{code}">[source]</a>'
    return f'<div class="call"><code>{line}</code></div>'


def _types(said: Any) -> str:
    """The types as Python writes them, with the quotes of this website."""
    said = said if isinstance(said, str) else getattr(said, "__name__", str(said))
    return escape(said.replace("'", '"'), quote=False)


def signature(path: Path) -> str:
    """How a function is called, what it says about itself, and its parameters."""
    name = path.stem
    drawn = path.parent.name == "plot"
    step = not drawn and not hasattr(ts, name)
    what = getattr(ts.plot if drawn else ts.Result if step else ts, name)
    path_ = _called(name, drawn)
    title = f"# `tabsummary.{path_}`\n\n"
    text_, args, gives, fails = _prose(what)
    text_ = _linked(text_, path)
    own = own_words(path)
    says = {k: own.pop(k, _ticks(v)) for k, v in _says(args).items()}
    shared = _shared(what)
    if drawn and name in ts.plot.__all__:
        for key in data_words() & says.keys() - own_words(path).keys():
            says[key] += " [All ways to write it](index.md#shared-parameters)"
    # A word of all figures, if this page explains what it does here.
    says |= {k: own.pop(k) for k in shared if k in own}
    rows = []
    for key, one in inspect.signature(what).parameters.items():
        if key in ("self", "words", "options", *shared) and key not in says:
            continue
        star = {one.VAR_POSITIONAL: "*", one.VAR_KEYWORD: "**"}.get(one.kind, "")
        if key not in says:
            sys.exit(f"{name}: the parameter {key} is not explained")
        about, default = _default(says.pop(key), one)
        about = _about(about, path, key)
        rows.append(f"`{star}{key}`{_kind(one)}{default}\n:   {about}\n")
    # Words that many functions share, and that stand only in the text.
    if own:
        sys.exit(f"{path}: no such parameter: {', '.join(own)}")
    for key, about in says.items():
        about, default = _default(about, None)
        about = _about(about, path, key)
        rows.append(f"`{key}`{default}\n:   {about}\n")
    line = call(path_ if step else f"tabsummary.{path_}", what)
    if step and hasattr(ts.SubjectData, name):
        text_ += (
            "\n\nYou can also call it on the result of "
            "[`subject_data`](subject_data.md). It then applies to all tables that you "
            "create from it."
        )
    out = f"{title}{line}\n\n{text_}\n"
    if rows:
        out += '\n## Parameters\n\n<div class="parameters" markdown>\n\n'
        out += "\n".join(rows) + "\n</div>\n"
    if shared:
        *some, last = [f"`{word}`" for word in shared]
        out += (
            f"\n## Shared parameters\n\n{', '.join(some)} and {last} are "
            "[the same in all figures](old.md#shared-parameters).\n"
        )
    back = _linked(gives, path) or (
        "A new table with this change. The original table does not change."
    )
    errors = "../errors.md" if drawn else "errors.md"
    about = "\n\n".join(
        f"[`{error}`]({errors})\n:   {' '.join(why.split())}\n"
        for error, why in re.findall(
            r"^(\w+): (.*(?:\n +.*)*)", _linked(fails, path), re.M
        )
    )
    out += f"\n## Returns\n\n{back}\n"
    if about:
        out += '\n## Raises\n\n<div class="parameters" markdown>\n\n'
        out += f"{about}\n</div>\n"
    return out


def _linked(words: str, path: Path) -> str:
    """Markdown, where the name of a function leads to its page."""
    drawn = path.parent.name == "plot"
    pages = {n: "" for g in REFERENCE["Tables"].values() for n in g[2].split()}
    plots = {n: "" for g in REFERENCE["Figures"].values() for n in g[2].split()}

    def link(found: re.Match[str]) -> str:
        before, name = found[1], found[2]
        if before == "ts." and name in OPTIONS:
            return f"[{found[0]}]({'../' * drawn}model_options.md#{name})"
        figure = before == "ts.plot." or (drawn and not before)
        if name not in (plots if figure else pages) or name in (path.stem, "errors"):
            return found[0]
        up = ("" if drawn else "plot/") if figure else "../" * drawn
        return f"[{found[0]}]({up}{name}.md)"

    parts = [" ".join(one.split()) for one in words.replace("``", "`").split("\n\n")]
    words = "\n\n".join(parts)
    if "](" in words:
        return words
    words = re.sub(r"`(ts\.plot\.|ts\.|Result\.|\.|)(\w+)(?:\(\))?`", link, words)
    return words.replace("`Result`", "[`Result`](" + "../" * drawn + "results.md)")


def options(name: str, path: Path) -> str:
    """One of the functions with the options of a model: its call and parameters."""
    what = getattr(ts, name)
    text_, args, _, _ = _prose(what)
    rows = []
    for key, about in _says(args).items():
        one = inspect.signature(what).parameters[key]
        about, default = _default(_ticks(about), one)
        rows.append(f"`{key}`{_kind(one)}{default}\n:   {about}\n")
    lines = "\n".join(rows)
    return (
        f"{call(f'tabsummary.{name}', what)}\n\n{_linked(text_, path)}\n\n"
        f'<div class="parameters" markdown>\n\n{lines}\n</div>'
    )


def statistics(_: Path) -> str:
    """The functions of ``ts.stat`` by subject, each with a link to its place."""
    grouped = [name for names in STATISTICS.values() for name in names.split()]
    there = {n for n in ts.stat.__all__ if inspect.isfunction(getattr(ts.stat, n))}
    if wrong := there.symmetric_difference(grouped):
        sys.exit(f"STATISTICS and ts.stat differ: {', '.join(sorted(wrong))}")
    out = []
    for group, names in STATISTICS.items():
        if group == "Search":  # `find` stands on the page itself
            continue
        out.append(f'## {group}\n\n<div class="functions" markdown>\n')
        out.append("| Name | What it does |\n|---|---|")
        for name in names.split():
            what = inspect.getdoc(getattr(ts.stat, name)) or ""
            says = " ".join(_ticks(what.split("\n\n")[0]).split())
            out.append(f"| [`{name}`](stat/{slug(group)}.md#{name}) | {says} |")
        out.append("\n</div>\n")
    return "\n".join(out)


def statistic(name: str) -> str:
    """One function of ``ts.stat``: its call, what it does, and all its parameters."""
    what = getattr(ts.stat, name)
    doc = inspect.getdoc(what) or ""
    about = re.split(r"\n(?:Parameters\n-+|Args:)\n", doc)[0]
    rows = []
    for key, one in inspect.signature(what).parameters.items():
        star = "*" if one.kind is one.VAR_POSITIONAL else ""
        says, default = _default(_word_of(name, key), one)
        rows.append(f"`{star}{key}`{_kind(one)}{default}\n:   {says}\n")
    lines = "\n".join(rows)
    return (
        f"{call(f'tabsummary.stat.{name}', what)}\n\n{_linked_stat(about, name)}"
        f'\n\n<div class="parameters" markdown>\n\n{lines}\n</div>'
    )


METHODS = {
    "Axes and grid": "x_axis y_axis x2_axis y2_axis axis_labels tick_labels axis_lines "
    "grid minor_grid border",
    "Legend and texts": "legend group title footnote panel_headings stats axis_table "
    "text_columns data_labels texts",
    "Lines, symbols and areas": "lines points fit_lines bars inner_bars bands boxes "
    "whiskers medians means outliers intervals censored marks arrows reflines shading "
    "brackets stripes",
    "Put something in": "add_line add_points add_bars add_table add_refline "
    "add_shading add_text add_bracket",
    "The whole figure": "font layout theme customize save show",
    "Read a figure": "numbers results notes alt",
}
"""The methods of a figure, by subject. Each subject has a page."""


def _method_link(name: str, up: str) -> str:
    group = next(g for g, some in METHODS.items() if name in some.split())
    return f"{up}figure/{slug(group)}.md#{name}"


def methods(_: Path) -> str:
    """The methods of a figure by subject, each with a link to its place."""
    home = ts.plot.Figure
    grouped = [name for names in METHODS.values() for name in names.split()]
    there = {n for n in dir(home) if not n.startswith("_")}
    if wrong := there.symmetric_difference(grouped):
        sys.exit(f"METHODS and Figure differ: {', '.join(sorted(wrong))}")
    out = []
    for group, names in METHODS.items():
        out.append(f'## {group}\n\n<div class="functions" markdown>\n')
        out.append("| Name | What it does |\n|---|---|")
        for name in names.split():
            says = _ticks((inspect.getdoc(getattr(home, name)) or "").split("\n\n")[0])
            out.append(f"| [`{name}`]({_method_link(name, '')}) | {says} |")
        out.append("\n</div>\n")
    return "\n".join(out)


def method(name: str) -> str:
    """One method of a figure: its call, what it does, and all its parameters."""
    what = getattr(ts.plot.Figure, name)
    text_, args, _, _ = _prose(what)
    known = {n for some in METHODS.values() for n in some.split()} - {name}
    text_ = re.sub(
        r"`\.?(\w+)(?:\(\))?`",
        lambda m: f"[{m[0]}]({_method_link(m[1], '../')})" if m[1] in known else m[0],
        text_.replace("``", "`"),
    )
    rows = []
    for key, about in _says(args).items():
        one = inspect.signature(what).parameters[key]
        star = {one.VAR_POSITIONAL: "*", one.VAR_KEYWORD: "**"}.get(one.kind, "")
        about, default = _default(_ticks(about), one)
        rows.append(f"`{star}{key}`{_kind(one)}{default}\n:   {about}\n")
    line = call(f"Figure.{name}", what).replace("<i>Self</i>", "<i>Figure</i>")
    out = f"{line}\n\n{text_}"
    if rows:
        lines = "\n".join(rows)
        out += f'\n\n<div class="parameters" markdown>\n\n{lines}\n</div>'
    return out


def parts(path: Path) -> str:
    """What you see in one figure, and the method that changes it."""
    from tabsummary.plot._nouns import NOUNS, SAYS, says_of
    from tabsummary.plot._parts import parts_of

    shown_ = parts_of(path.stem)
    out = ["| Part | Method | At first |", "|---|---|---|"]
    axes = {"x_axis": True, "y_axis": True} if "axis_lines" in shown_ else {}
    # A part with a sentence of its own is always there, such as the names of stages.
    when = {k: v for k, v in _WHEN.items() if k not in SAYS.get(path.stem, {})}
    when |= _WHEN_IN.get(path.stem, {})
    for name, first in (axes | shown_).items():
        if hasattr(ts.plot.Figure, name):
            part_ = f"**{NOUNS[name].name}.** {says_of(path.stem, name)}"
            says = when.get(name, "shown" if first else "hidden")
            link = f"[`.{name}()`]({_method_link(name, '../')})"
            out.append(f"| {part_} | {link} | {says} |")
    return "\n".join(out)


_WHEN = {
    "title": "without text",
    "footnote": "shown",
    "reflines": "after `.add_refline()`",
    "legend": "with groups",
    "panel_headings": "with `panels`",
}
"""Parts that depend on what the figure was given."""
_WHEN_IN = {
    "scatter": {"fit_lines": "with `fit`", "bands": 'with `fit="linear"`'},
    "swimmer": {
        "inner_bars": "with `inner_bars`", "marks": "with `marks`",
        "arrows": "with `ongoing`", "data_labels": 'with `"text"` in `marks`',
    },
}  # fmt: skip
"""The same for the parts of one figure."""


def _word_of(name: str, key: str) -> str:
    """What a parameter means, from the first place that says it."""
    if own := stat_words.OWN.get(f"{name}.{key}"):
        return own
    also = [n for n, some in stat_words.MODELS.items() if name in some.split()]
    for one in (name, *reversed(also)):
        doc = inspect.getdoc(getattr(ts.stat, one)) or ""
        told = _says(doc.partition("\nArgs:\n")[2])
        table = doc.partition("\nParameters\n----------\n")[2]
        for part_ in re.split(r"\n(?=\S)", table):
            keys, _, about = part_.partition("\n")
            told |= dict.fromkeys(keys.split(", "), about)
        if key in told:
            return _ticks(" ".join(told[key].split()))
    if key not in stat_words.SHARED:
        sys.exit(f"ts.stat.{name}: the parameter {key} is not explained")
    return stat_words.SHARED[key]


def _linked_stat(words: str, here: str) -> str:
    """A docstring as Markdown. The name of another function leads to its place."""
    pages = {n: slug(g) for g, some in STATISTICS.items() for n in some.split()}
    own = inspect.signature(getattr(ts.stat, here)).parameters

    def link(found: re.Match[str]) -> str:
        name = found[1]
        if name not in pages or name in (here, *own):
            return found[0]
        page = "../stat" if name == "find" else pages[name]
        return f"[{found[0]}]({page}.md#{name})"

    words = words.replace("``", "`").replace("The words are those of `poisson`.", "")
    lines: list[str] = []
    for line in words.split("\n"):
        if line.startswith("- ") and lines and not lines[-1].startswith(("- ", "  ")):
            lines.append("")  # Markdown wants a gap above a list.
        lines.append(line)
    return re.sub(r"`(\w+)(?:\(\))?`", link, "\n".join(lines))


_PARAMETERS = re.compile(r"^## Parameters\n(.*?)(?=^## )", re.M | re.S)


def own_words(path: Path) -> dict[str, str]:
    """The parameters that the page itself explains, in its part ``## Parameters``.

    They are longer than in the docstring: each form that you can write, what happens
    if you leave it out, and what to look out for.
    """
    found = _PARAMETERS.search((DOCS / path).read_text("utf-8"))
    pairs = re.findall(
        r"^`(\w+)`\n:   (.*?)(?=^`\w+`\n:|\Z)", found[1] if found else "", re.M | re.S
    )
    return {key: about.rstrip() for key, about in pairs}


def data_words() -> set[str]:
    """The words about the rows and groups that all figures share."""
    index = (DOCS / "reference/plot/index.md").read_text("utf-8")
    return set(re.findall(r"^`(\w+)`\n:   ", index, re.M))


def slug(head: str) -> str:
    """The name of a heading, as the website makes it."""
    return re.sub(r"[-\s]+", "-", re.sub(r"[^\w\s-]", "", head).strip().lower())


def _about(about: str, path: Path, key: str) -> str:
    """The words about a setting, with a link to its first example."""
    examples = (DOCS / path).read_text("utf-8").partition("\n## Examples\n")[2]
    parts = re.findall(r"^### ([^\n]*)\n(.*?)(?=^### |\Z)", examples, re.M | re.S)
    named = [head for head, _ in parts if re.search(rf"`{key}=?`", head)]
    used = [head for head, code in parts if re.search(rf"\b{key}=", code)]
    if not (heads := named or used):
        return about
    if re.search(r"\n\n(?! )", about):  # the link would be shown as code
        sys.exit(f"{path}: the words about {key} end in a text of the page")
    return f"{about}\n\n    [See the example](#{slug(heads[0])})"


def _says(args: str) -> dict[str, str]:
    """What a docstring says about each word. Words that are explained in another
    function, ``levels, pool: As in `ts.summary`.``, take the text from there."""
    out = {}
    for keys, about in re.findall(
        r"^    \*{0,2}([\w, ]+?): (.*(?:\n        .*)*)", args, re.M
    ):
        for key in keys.split(", "):
            other = re.match(r"As in `ts\.(\w+)`", about)
            source = _says(_prose(getattr(ts, other[1]))[1]) if other else {}
            out[key] = source.get(key, about)
    return out


def _shared(what: Any) -> list[str]:
    """The words of all figures that this one takes."""
    doc = inspect.getdoc(what) or ""
    return re.findall(r"^    (\w+): ", doc.partition("Shared parameters:")[2], re.M)


def figure_words(path: Path) -> str:
    """The parameters that all figures share which are not rebuilt yet."""
    from tabsummary import _old_plot

    says, kinds = {}, {}
    for name in _old_plot.__all__:
        what = getattr(_old_plot, name)
        found = _says((inspect.getdoc(what) or "").partition("Shared parameters:")[2])
        kinds |= {k: inspect.signature(what).parameters[k] for k in found}
        says |= found
    says = {k: _ticks(v) for k, v in says.items()} | own_words(path)
    rows = []
    for key, about in says.items():
        about, default = _default(about, None)
        about = _about(about, path, key)
        rows.append(f"`{key}`{_kind(kinds[key])}{default}\n:   {about}\n")
    lines = "\n".join(rows)
    return f'<div class="parameters" markdown>\n\n{lines}\n</div>'


def _ticks(words: str) -> str:
    return " ".join(words.split()).replace("``", "`")


def _prose(what: Any) -> tuple[str, str, str, str]:
    """A docstring: its text, its parameters, what comes back, and the errors."""
    doc = inspect.getdoc(what) or ""
    doc = re.split(r"\n(?:Examples|Shared parameters):\n", doc)[0]
    parts = re.split(r"\n(Args|Returns|Raises):\n", doc)
    found = dict(zip(parts[1::2], parts[2::2], strict=True))
    args = re.split(r"\n(?=\S)", found.get("Args", ""), maxsplit=1)[0]
    gives, fails = (
        textwrap.dedent(found.get(k, "")).strip() for k in ("Returns", "Raises")
    )
    return parts[0].strip(), args, gives, fails


def _kind(one: Any) -> str:
    said = kind(str(one.annotation), one.default is one.empty)
    return f' <span class="kind">{said}</span>'


def _default(about: str, one: Any) -> tuple[str, str]:
    """The text without its ``Default: ...``, and the default beside the name."""
    default = ""
    if one is not None and one.default not in (one.empty, None):
        default = repr(one.default)
        if isinstance(one.default, str):
            default = json.dumps(one.default)
        default = f"`{default}`"
    first, _, rest = about.partition("\n\n")
    if found := re.search(r"(?:^|\s)Default:\s([^\n]+(?:\n    \S[^\n]*)*)$", first):
        words = " ".join(found[1].split())
        if not re.search(r"[.:;] \S", words) and len(words) < 60:
            default = words.removesuffix(".")
            first = first[: found.start()].rstrip()
            about = first + ("\n\n" + rest if rest else "")
    return about, f' <span class="default">Default: {default}</span>' if default else ""


def _entries() -> dict[str, tuple[Any, ...]]:
    """All statistics, by the subject of their module."""
    import importlib
    import pkgutil

    out = {}
    for module in pkgutil.iter_modules(ts.stat.__path__):
        if not module.name.startswith("_"):
            one = importlib.import_module(f"tabsummary.stat.{module.name}")
            if entries := getattr(one, "CATALOGUE", ()):
                out[module.name] = entries
    return out


SUBJECTS = {
    "numbers": "Continuous data: means, spread, shape, correlation",
    "ranks": "Rank tests",
    "shares": "Percentages",
    "strata": "Stratified analyses of percentages",
    "rates": "Incidence rates",
    "survival": "Time to event",
    "competing": "Competing events",
    "multiple": "Multiple testing",
    "linear": "Linear models",
    "logistic": "Logistic models",
    "count": "Models for counts",
    "cox_model": "Cox models",
    "mmrm": "Mixed models for repeated measures",
    "other_models": "Other models",
    "agreement": "Agreement and diagnostic accuracy",
    "relation": "Distribution and smoothing",
    "survey": "Survey data",
}


def catalogue(_: Path) -> str:
    """Every statistic with its names in SAS and R."""
    out = []
    entries = _entries()
    for name in sorted(entries, key=lambda n: [*SUBJECTS, n].index(n)):
        out.append(f"## {SUBJECTS.get(name, name.replace('_', ' ').capitalize())}\n")
        out.append('<div class="names" markdown>\n')
        out.append("| What | Here | SAS | R |\n|---|---|---|---|")
        for e in entries[name]:
            here = "<br>".join(
                f"`{x}`" for x in (e.in_table, e.direct) if x and x != "-"
            )
            what = f"**{e.name}**<br>{_cell(e.question)}"
            out.append(f"| {what} | {_cell(here)} | {_cell(e.sas)} | {_cell(e.r)} |")
        out.append("\n</div>\n")
    return "\n".join(out)


def _cell(words: str) -> str:
    return (
        words.replace("|", "\\|").replace("\n", " ").replace("_", "\\_")
        if ("`" not in words)
        else words.replace("|", "\\|")
    )


def checked(_: Path) -> str:
    """How many numbers are compared with which source."""
    folder = ROOT / "validation/expected"
    kinds: dict[str, Counter[str]] = {}
    for file in sorted(folder.glob("*.csv")):
        with file.open(encoding="utf-8") as rows:
            for row in csv.DictReader(rows):
                kind = _source(row.get("source") or "")
                name = re.sub(r"_(r|sas)$", "", file.stem)
                kinds.setdefault(name, Counter())[kind] += 1
    out = ["| Part | " + " | ".join(HEADS) + " | Together |"]
    out.append("|---" + "|---:" * (len(HEADS) + 1) + "|")
    whole: Counter[str] = Counter()
    for name, counts in kinds.items():
        whole += counts
        cells = [str(counts[h] or "") for h in HEADS]
        label = SUBJECTS.get(name, name.replace("_", " ").capitalize())
        out.append(f"| {label} | {' | '.join(cells)} | {counts.total()} |")
    cells = [str(whole[h] or "") for h in HEADS]
    out.append(f"| **All** | {' | '.join(cells)} | **{whole.total()}** |")
    return "\n".join(out)


def _source(words: str) -> str:
    if words.startswith("SAS"):
        return HEADS[0]
    own = words.startswith(("Formula", "Published"))
    return HEADS[2] if own else HEADS[1]


HEADS = ("SAS manual or output", "R", "Paper or formula")


def total(_: Path) -> str:
    """How many expected values there are."""
    count = 0
    for file in (ROOT / "validation/expected").glob("*.csv"):
        with file.open(encoding="utf-8") as rows:
            count += sum(1 for _ in csv.DictReader(rows))
    return f"{count:,}"


def words(_: Path) -> str:
    """Every statistic of a column of numbers, with a real example."""
    import pandas as pd
    from words import NUMBERS

    placebo = pd.read_csv(EXAMPLES_OF / "data/adsl.csv").query("TRT01A == 'Placebo'")
    out = []
    for group, some in NUMBERS.items():
        out.append(f"### {group}\n")
        out.append("| Statistic | Meaning | Formula | Default | Example |")
        out.append("|---|---|---|---|---|")
        for word, about, formula in some:
            made = ts.summary(placebo, ["WEIGHTBL"]).stats(f"x: {word}")
            cell = " ".join(made.frame.iloc[-1, -1].split())
            default = default_of(word)
            out.append(f"| `{word}` | {about} | {formula} | {default} | {cell} |")
        out.append("")
    return "\n".join(out)


def default_of(word: str) -> str:
    from tabsummary import _words
    from tabsummary._steps import DEFAULTS

    kind = _words.kind_of(word)
    plain = {
        "whole": "integer", "centre": "`data+1`", "spread": "`data+2`",
        "same": "`data`", "stars": "none",
    }  # fmt: skip
    return plain.get(kind) or f"`{DEFAULTS['ratio' if kind == 'effect' else kind]}`"


def other_words(_: Path) -> str:
    """The words of counts, percents and comparisons."""
    from words import OTHERS

    out = ["| Statistic | Meaning | Default | Example |", "|---|---|---|---|"]
    for word, about, example_ in OTHERS:
        default = (
            "as the values"
            if word == "difference"
            else default_of(word.removesuffix(" to 24"))
        )
        out.append(f"| `{word}` | {about} | {default} | {example_.strip('`')} |")
    return "\n".join(out)


def files(_: Path) -> str:
    """The tables of the examples."""
    import pandas as pd

    out = ["| File | Rows | Columns |\n|---|---:|---|"]
    for file in sorted((EXAMPLES_OF / "data").glob("*.csv")):
        data = pd.read_csv(file)
        names = ", ".join(f"`{c}`" for c in data.columns)
        out.append(
            f"| [`{file.name}`](examples/data/{file.name}) | {len(data)} | {names} |"
        )
    return "\n".join(out)


def _in_guide(name: str) -> str:
    """From a page of figures in the guide."""
    return _method_link(name, "../../reference/")


LISTS = {
    "graph_layout": lambda _: graph_layout(
        lambda name: _in_guide(name).replace(".md", ".html")
    ),
    "graph_names": lambda _: graph_names(_in_guide),
    "signature": signature,
    "figure_words": figure_words,
    "statistics": statistics,
    "methods": methods,
    "parts": parts,
    **{name: partial(options, name) for name in OPTIONS},
    "catalogue": catalogue,
    "checked": checked,
    "files": files,
    "total": total,
    "words": words,
    "other_words": other_words,
}


# ---- everything -------------------------------------------------------------


def main() -> None:
    shutil.rmtree(SITE, ignore_errors=True)
    skip = shutil.ignore_patterns("*.py", "mkdocs.yml", ".DS_Store")
    shutil.copytree(DOCS, OUT, ignore=skip)
    shutil.copy(ROOT / "validation/how-we-validate.pdf", OUT / "guide")
    skill = str(OUT / "tabsummary-skill")
    shutil.make_archive(skill, "zip", ROOT / "skills", "tabsummary")
    (OUT / "examples").mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT / "examples/data.zip", "w", zipfile.ZIP_DEFLATED) as box:
        for file in sorted((EXAMPLES_OF / "data").iterdir()):
            if not file.name.startswith("."):
                box.write(file, f"data/{file.name}")
    names = _names()
    there = {path.stem for path in EXAMPLES_OF.glob("*.py")}
    if there != set(names) and not DRAFT:
        sys.exit(f"Not in a group of examples: {there ^ set(names)}")
    names = [name for name in names if name in there]
    pages = [path.relative_to(DOCS) for path in DOCS.rglob("*.md")]
    made, late = Made(), []
    with ProcessPoolExecutor(2) as pool:
        done = pool.map(page, pages)
        ran = dict(zip(names, pool.map(example, names), strict=True))
        for more, not_yet in done:
            made.update(more)
            late += not_yet
    late += [one for one in ran.values() if isinstance(one, str)]
    good = {name: one for name, one in ran.items() if not isinstance(one, str)}
    for name, one in good.items():
        made.update(one[3])
        if one[2]:
            print(f"{name}: {one[2][:200]}")
    file = OUT / "examples/index.md"
    list_ = outputs(good)
    file.write_text(file.read_text("utf-8").replace("{{outputs}}", list_), "utf-8")
    for name, words_ in reference().items():
        file = OUT / f"reference/{name}.md"
        file.parent.mkdir(exist_ok=True)
        if file.exists():
            words_ = file.read_text("utf-8").replace("{{boxes}}", words_)
        file.write_text(words_, "utf-8")
    described = findable.describe(OUT)
    config = (DOCS / "mkdocs.yml").read_text("utf-8")
    config = config.replace("  # lists\n", menu(good))
    if DRAFT:
        config = config.replace("strict: true", "strict: false")
    (SITE / "mkdocs.yml").write_text(config, "utf-8")
    built = subprocess.run(
        [Path(sys.executable).parent / "zensical", "build", "-f", SITE / "mkdocs.yml"],
        capture_output=True,
        text=True,
    )
    if built.returncode or "No issues found" not in built.stdout + built.stderr:
        said = re.sub(r"\x1b\[[\d;]*m", "", built.stdout + built.stderr)
        if not DRAFT:
            sys.exit(said)
        print(*dict.fromkeys(re.findall(r"\[ (.*?) \]", said)), sep="\n")
    fill(made)
    about = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
    web = about["urls"]["Homepage"]
    words = findable.llms(about["name"], about["description"], web, described)
    (SITE / "_site/llms.txt").write_text(words, "utf-8")
    if late:
        print("Does not run yet:", *late, sep="\n  ")
    # A new figure needs a page in docs/reference/plot, a place in REFERENCE, and an
    # example with its name in EXAMPLES.
    figures = {n for n, one in vars(ts.plot).items() if inspect.isfunction(one)}
    lost = figures - {path.stem for path in (DOCS / "reference/plot").glob("*.md")}
    if lost := {name for name in lost if name[0] != "_"}:
        print("Figures without a page:", *sorted(lost))
    shutil.rmtree(DONE, ignore_errors=True)
    SITE.rename(DONE)
    print(f"Open {DONE / '_site/index.html'}")


def fill(made: Made) -> None:
    """Put the finished HTML in the place of its words."""
    left = dict(made)
    # A new look gets a new address, so that no browser shows an old one.
    look = hashlib.sha1((DOCS / "style.css").read_bytes()).hexdigest()[:8]
    word = re.compile(r"(?:<p>)?(MADE-[\w-]+?-END)(?:</p>)?")
    for file in (SITE / "_site").rglob("*.html"):
        old = file.read_text("utf-8")
        new = word.sub(lambda found: left.pop(found[1]), old)
        new = new.replace('style.css">', f'style.css?{look}">')
        if file.parent.name == "examples":  # The menu is short, the title is not.
            head = re.search(r"<h1[^>]*>(.*?)<a ", new, re.S)
            title = re.search(r"<title>.* - ", new)
            new = new.replace(title[0], f"<title>{head[1]} - ")
        if new != old:
            file.write_text(new, "utf-8")
    index = SITE / "_site/search.json"
    index.write_text(word.sub("", index.read_text("utf-8")), "utf-8")
    if left:
        sys.exit(f"Not on any page: {list(left)}")


def _names() -> list[str]:
    return [
        n for some in EXAMPLES.values() for one in some.values() for n in one.split()
    ]


if __name__ == "__main__":
    main()
