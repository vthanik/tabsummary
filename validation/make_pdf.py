"""Makes ``how-we-validate.pdf``: each test with its call and its number, side by side.

Run it with ``uv run python validation/make_pdf.py``. It compares everything again with
the code of ``run.py``, so no number in the PDF is typed in by hand. ``calls.toml`` says
what is shown. It stops if a number is missing, or if somebody differs without a reason.
"""

from __future__ import annotations

import math
import re
import sys
import tomllib
from collections import Counter
from datetime import date
from importlib.metadata import version
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import pandas as pd  # noqa: E402
import run  # noqa: E402
import tabular_report as tr  # noqa: E402
from run import DIFFERENT, EQUAL, SAS_RUN, SKIPPED, SOURCES, Line  # noqa: E402

import tabular_summary as ts  # noqa: E402

NAMES = {"SAS": "SAS manual"} | {s: s for s in SOURCES[1:]}
PDF = HERE / "how-we-validate.pdf"
PACKAGES = ("scipy", "statsmodels", "lifelines", "pandas", "numpy")
ANY = " ".join(f"{p}:" for p in PACKAGES)
GREY, RED, LIGHT = "#595959", "#b3261e", "0.25pt solid #c8c8c8"
Calls = dict[str, Any]
Lines = dict[tuple[str, str], Line]


# What is printed


def number(value: float | None, x: Line, more: int = 2) -> str:
    """Our digits: some more than SAS printed, so that the reader can round himself."""
    if value is None or not math.isfinite(value):
        return "none"
    if x.sas is None:
        return f"{value:.{4 + more}g}"
    if x.sas[0] == "<":
        return f"{value:.{1 + more}g}"
    if value == round(value) and x.decimals == 0:
        return f"{value:.0f}"
    if x.decimals > 5:
        more -= 1 if x.decimals < 8 else 2
    return f"{value:.{x.decimals + more}f}"


def python_value(x: Line, call: str) -> float | None:
    """The number of the first package that the call names. If one differs: that one."""
    named = [p for p in PACKAGES if re.search(rf"\b{p}:", call)]
    found = [
        v for p in named for k, v in x.python.items() if k.split()[0] == p
    ]  # In the order of the call.
    wrong = [v for v in found if not run.near(v, x.ours, x.r_tolerance)]
    return next(iter([*wrong, *found]), None)


def beside(x: Line, call: str) -> dict[str, str]:
    """The five numbers. A difference is never hidden by too few digits."""
    values = {"SAS run": x.run, "R": x.r, "Python": python_value(x, call)}
    digits = 2
    for s, v in values.items():
        while (
            x.result(s) == DIFFERENT
            and v is not None
            and digits < 12
            and number(v, x, digits) == number(x.ours, x, digits)
        ):
            digits += 1
    return {
        "SAS": x.sas if x.sas is not None else "none",
        "SAS run": number(x.run, x, digits),
        "R": number(x.r, x, digits),
        "Python": number(values["Python"], x, digits),
        "ours": number(x.ours, x, digits),
    }


def same(x: Line, numbers: dict[tuple[str, str], int]) -> str:
    """Yes, or no with the number of the reason. The reason says who differs."""
    results = {s: x.result(s) for s in SOURCES}
    if set(results.values()) == {SKIPPED}:
        return "none"
    wrong = [str(numbers[s, run.kind(x.why[s])]) for s in differ(x)]
    return f"no ({', '.join(wrong)})" if wrong else "yes"


def differ(x: Line) -> list[str]:
    return [s for s in SOURCES if x.result(s) == DIFFERENT]


# What must be true before a page is made


def by_name(lines: list[Line]) -> Lines:
    return {(x.example, x.element): x for x in lines}


def scripts(pattern: str) -> str:
    return "\n".join(p.read_text("utf-8") for p in sorted(HERE.glob(pattern)))


def problems_of(calls: Calls, lines: Lines) -> list[str]:
    """What is shown but not there. The list must be empty."""
    out = []
    code = {
        "r": scripts("*/check/*.R") + scripts("r/make.R") + scripts("runs/*.R"),
        "python": scripts("*/others/*.py"),
        "ours": scripts("*/ours/*.py"),
    }
    for t in [*calls["test"], *calls.get("pilot", [])]:
        name = t.get("test") or t["what"]
        for side, text in code.items():
            words = re.findall(r"([A-Za-z_][\w.]*)\(", t.get(side, ""))
            words = [w.rsplit(".", 1)[-1] if side != "r" else w for w in words]
            # In a sentence such as "summary(m), values logtest" only names count.
            out += [
                f"{name}: {w}() stands in no script of {side}"
                for w in words
                if not re.search(rf"(?<!\w){re.escape(w)}\b", text)
            ]
        for label, element in t["show"].items():
            x = lines.get((t["example"], element))
            if x is None:
                out.append(f"{name}: there is no '{element}' in {t['example']}")
                continue
            missing = {
                "sas": x.sas is None and (x.run is None or t.get("sas") == "none"),
                "r": x.r is None,
                "ours": "ours" in x.why,
            }
            for side, gone in missing.items():
                if side in t and not t[side].startswith("none") and gone:
                    out.append(f"{name}, {label.strip()}: no number of {side}")
                if t.get(side) == "none" and not gone:
                    out.append(f"{name}, {label.strip()}: {side} has a number, no call")
            if "python" in t and x.python and python_value(x, t["python"]) is None:
                out.append(f"{name}, {label.strip()}: the call names no {[*x.python]}")
        if "python" in t and t["python"] != "none":
            found = [lines.get((t["example"], e)) for e in t["show"].values()]
            if not any(x and x.python for x in found):
                out.append(f"{name}: no number of python")
    return out


# The tables


# How wide the letters of Arial are, in thousandths of the font size.
WIDTHS = {
    222: "ijl", 191: "'", 278: " !,./:;I[\\]ft", 333: "()-`r", 334: "{}", 260: "|",
    355: '"', 389: "*", 469: "^", 500: "Jcksvxyz", 556: "#$0123456789?L_abdeghnopqu",
    584: "+<=>~", 611: "FTZ", 667: "&ABEKPSVXY", 722: "CDHNRUw", 778: "GOQ",
    833: "Mm", 889: "%", 944: "W", 1015: "@",
}  # fmt: skip
WIDE = {c: w for w, letters in WIDTHS.items() for c in letters}


def wrapped(text: str, inches: float, size: float = 7) -> list[str]:
    """The text in lines. A long name is cut after a sign, not a letter."""

    room = (inches * 72 - 7) / size * 1000  # 3 points of padding on each side.

    def width(s: str) -> int:
        return sum(WIDE.get(c, 1015) for c in s)

    lines = [""]
    for word in text.split():
        joined = f"{lines[-1]} {word}".strip()
        if width(joined) <= room:
            lines[-1] = joined
            continue
        if width(word) <= room:
            lines.append(word)
            continue
        lines += [""] if lines[-1] else []
        for part in re.split(r"(?<=[._:(,=/*\-])(?=\w)|(?<=[a-z])(?=[A-Z])", word):
            if lines[-1] and width(lines[-1] + part) > room:
                lines.append("")
            lines[-1] += part
    return [x for x in lines if x]


COLUMNS = {
    "method": ("Method", 0.85),
    "test": ("Test, and name of the example", 0.96),
    "statistic": ("Statistic", 0.94),
    "sas": ("SAS call", 1.02),
    "r": ("R call", 1.02),
    "python": ("Python call", 1.02),
    "ours": ("Our call", 1.02),
    "SAS": ("SAS manual", 0.69),
    "SAS run": ("SAS run", 0.69),
    "R": ("R", 0.69),
    "Python": ("Python", 0.69),
    "us": ("Ours", 0.69),
    "same": ("Same?", 0.58),
}


def rows_of(
    calls: Calls, lines: Lines, numbers: dict[tuple[str, str], int]
) -> pd.DataFrame:
    """One printed line for each number. The calls run down beside the numbers."""
    out = []
    for block, t in enumerate(calls["test"]):
        shown = [lines[t["example"], e] for e in t["show"].values()]
        text = {side: t[side] for side in ("sas", "r", "python", "ours")}
        if text["sas"] == "none":
            text["sas"] = "none: SAS has no such number"
        if text["python"] == "none":
            text["python"] = f"none: {shown[0].no_python}"
        if text["ours"] == "none":
            text["ours"] = f"none: {shown[0].why['ours']}"
        down = {k: wrapped(v, COLUMNS[k][1]) for k, v in text.items()}
        name = wrapped(t["test"], COLUMNS["test"][1])
        down["test"] = name + wrapped(t["example"], COLUMNS["test"][1])
        for i in range(max(len(shown), *map(len, down.values()))):
            row = {k: v[i] if i < len(v) else "" for k, v in down.items()}
            row |= {"block": block, "first": i == 0 and block > 0}
            row |= {"method": t["method"], "grey": i >= len(name)}
            row |= dict.fromkeys(("statistic", *SOURCES, "us", "same", "wrong"), "")
            if i < len(shown):
                b = beside(shown[i], t["python"])
                row |= {"statistic": [*t["show"]][i].strip(), "us": b["ours"]}
                row |= {s: b[s] for s in SOURCES}
                row["same"] = same(shown[i], numbers)
                row["wrong"] = "|".join(differ(shown[i]))
            out.append(row)
    return pd.DataFrame(out)


def paper(report: tr.Report, size: float = 7, **more: Any) -> tr.Report:
    packages = ("tabular-summary", "scipy", "statsmodels", "lifelines")
    made = ", ".join(f"{p} {version(p)}" for p in packages)
    of_r = {r["from"] for r in run.rows(HERE / "sas" / "r_results.csv")}
    made += "".join(f", {w[:-6]}" for w in of_r if re.fullmatch(r"R [\d.]+ stats", w))
    return (
        report.page(
            size="a4", orientation="landscape", margins=[0.4, 0.4, 0.4, 0.4],
            font="Arial", font_size=size,
            page_header={"left": "How we validate tabular-summary"},
            page_footer={
                "left": f"Made on {date.today():%d %B %Y} with {made}",
                "right": "Page {page} of {npages}",
            },
            spacing={"footnote": (0, 1)}, **more,
        )
        .style(part="title", align="left")
        .style(part="page_header", font_size=7, color=GREY)
        .style(part="page_footer", font_size=7, color=GREY)
    )  # fmt: skip


def page(report: tr.Report, size: float = 7, **more: Any) -> tr.Report:
    sides = {"left": 3, "right": 3}
    return (
        paper(report, size, full_width=True, **more)
        .style(part="header", valign="bottom", padding=sides | {"top": 2, "bottom": 2})
        .style(padding=sides)
    )


def said(text: str) -> str:
    """A curly bracket in a title or a note stands for itself."""
    return text.replace("{", "{{").replace("}", "}}")


def red(report: tr.Report, d: pd.DataFrame) -> tr.Report:
    """Who differs, and the "no" behind it, in red."""
    if d.wrong.any():
        report = report.style(rows=lambda d: d.wrong != "", columns="same", color=RED)
    for s in SOURCES:
        theirs = d.wrong.str.split("|").map(lambda w, s=s: s in w)
        if theirs.any():
            report = report.style(
                rows=lambda d, s=s: d.wrong.str.split("|").map(lambda w: s in w),
                columns=s,
                color=RED,
            )
    return report


def first_page(lines: Lines) -> tr.Report:
    name = "ttest_two_groups"
    path = HERE / "sas" / "examples" / name
    data = pd.read_csv(path / "data.csv")
    scores = {k: " ".join(str(v) for v in g.score) for k, g in data.groupby("group")}
    show = {
        "Difference of the means": "difference",
        "t (the test statistic)": "pooled t",
        "Lower end of the 95% interval": "pooled low",
        "Upper end of the 95% interval": "pooled high",
        "p-value": "pooled p",
    }
    shown = {k: lines[name, e] for k, e in show.items() if (name, e) in lines}
    body = [
        {"what": k, **beside(x, ANY), "same": same(x, {})} for k, x in shown.items()
    ]
    p = shown["p-value"]
    call = {"what": "What we typed", "SAS": "PROC TTEST;\nCLASS Gender;\nVAR Score;"}
    call |= {"SAS run": "the same"}
    call |= {"R": "t.test(x, y,\nvar.equal = TRUE)", "same": ""}
    call |= {"Python": "stats.ttest_ind(x, y)"}
    call |= {"ours": "ts.stat.t_test(x, y,\nequal_variances=True)"}
    title = [
        "How we check the numbers of tabular-summary",
        "tabular-summary is a Python package. It calculates the numbers for the tables "
        "of a clinical study, such as means and p-values. This paper shows how we "
        "check them, test by test.",
        "",
        "What we do",
        "1. We look for a result that somebody else has published: printed output of "
        "SAS in a manual or on a public web page, with its data.",
        "2. We run the same steps in SAS ourselves, to see more digits than the manual "
        "prints.",
        "3. We calculate the same result from the same data with tabular-summary.",
        "4. We calculate it again in R, and in Python where a package has the test.",
        "5. A program puts the numbers beside each other and compares them digit by "
        "digit. The same program fills this paper, so nobody types our "
        "results by hand.",
        "",
        "Words",
        "p-value: how often chance alone gives a difference this large or larger, if "
        "in truth there is none. A small p-value speaks against chance.",
        "95% interval: a range around the result, from the lower to the upper end. It "
        "shows how exact the result is.",
        "Standard error: how far the result would typically move if the study was done "
        "again with other people.",
        "df (degrees of freedom): how much information is behind a test. It "
        "goes into the p-value.",
        "Call: the line that you type to get the result. ts is short for "
        "tabular_summary.",
        "",
        "One example from the data to the result",
        f"Seven women and seven men have a score. Women: {scores['f']}. "
        f"Men: {scores['m']}. Do the two means differ? A t-test answers this. The "
        "scores and the SAS numbers stand in the manual of PROC TTEST.",
    ]
    notes = [
        "When do we say that two numbers are equal?",
        "SAS manual: our number, rounded as SAS printed it, shows the same digits. "
        f"Here SAS printed {p.sas}. We have {number(p.ours, p, 4)}, which rounds to "
        f"{p.sas}. So they are equal.",
        "SAS run, R and Python: the two numbers differ by less than "
        f"{run.R_TOLERANCE * 1e6:.0f} part in a million. Some models are found step by "
        "step. For R the limit is then wider, and the files r_results.csv name it.",
        "A number that is not equal is always shown as not equal, even if we know why.",
    ]
    labels = {
        "what": "",
        "SAS": "SAS (published)",
        "SAS run": "SAS (run by us)",
        "R": "R (run by us)",
        "Python": "Python (run by us)",
        "ours": "tabular-summary",
        "same": "Same?",
    }
    r = page(tr.Report(pd.DataFrame([call, *body]), columns=labels), 9.5)
    r = r.title(*map(said, title)).footnote(*map(said, notes))
    heads = [i for i, w in enumerate(title, 1) if i == 1 or title[i - 2] == ""]
    r = r.style(part="title", bold=False).style(part="title", rows=heads, bold=True)
    r = r.style(part="footnote", rows=1, bold=True)
    r = r.style(part="title", rows=1, font_size=14)
    r = r.style(columns="what", width=2.4).style(columns="same", width=0.7)
    return r.page(spacing={"title": (0, 1), "footnote": (1, 1)})


def totals_page(groups: dict[str, list[Line]], calls: Calls) -> tr.Report:
    topics, body = calls["topics"], []

    def row(group: str, name: str, mine: list[Line]) -> dict[str, Any]:
        out = {"group": group, "topic": name, "all": len(mine)}
        out["examples"] = len({x.example for x in mine})
        for s in SOURCES:
            c = Counter(x.result(s) for x in mine)
            out |= {f"{s} {k}": c[k] for k in (EQUAL, DIFFERENT, SKIPPED)}
        return out

    for title, lines in groups.items():
        for p in sorted({x.procedure for x in lines}):
            if p.isupper() and p not in topics:
                raise SystemExit(f"calls.toml has no plain name for the topic {p}")
            name = topics.get(p, p if p[:2] == "t-" else p[0].upper() + p[1:])
            body.append(row(title, name, [x for x in lines if x.procedure == p]))
        body.append(row(title, "Together", lines))
    everything = [x for g in groups.values() for x in g]
    body.append(row("All examples", "Together", everything))
    differs = [x for x in everything if x.result("SAS run") == DIFFERENT]
    gone, early = len(differs), sum(x.why["SAS run"] == run.EARLY for x in differs)
    d = pd.DataFrame(body)
    labels = {"topic": "Topic", "examples": "Examples", "all": "Numbers"}
    for s in SOURCES:
        labels |= {f"{s} {EQUAL}": "equal", f"{s} {DIFFERENT}": "different"}
        labels |= {f"{s} {SKIPPED}": "not compared"}
    r = page(tr.Report(d, columns=labels), 7.5)
    r = r.title(
        "Table 1. How many numbers we compared",
        "Each number of tabular-summary against the same number of SAS, R and Python. "
        f"SAS manual: printed by somebody else. SAS run: SAS {SAS_RUN}.",
    ).style(part="title", rows=2, bold=False)
    r = r.groups("group", display="row", blank_line=False)
    r = r.spanners(
        {NAMES[s]: [f"{s} {k}" for k in (EQUAL, DIFFERENT, SKIPPED)] for s in SOURCES}
    )
    r = r.style(spanner=[*NAMES.values()], align="center")
    r = r.style(rows={"topic": "Together"}, bold=True, border_top=LIGHT)
    r = r.style(columns="topic", width=3.0)
    r = r.style(columns=[*labels][1:], align="right")
    r = r.style(columns=[*labels][1:], part="header", align="right")
    return r.footnote(
        "Different: we know the reason, wholly or in part. Table 4 gives every "
        "reason with its count. If a number differs without a reason, this paper "
        "cannot be made.",
        f"SAS run: {early} of the {gone} numbers that differ are equal if SAS gets "
        "stricter limits for the end of its steps.",
        "Not compared: the manual did not print this number, we did not run it "
        "in SAS, the Python packages have no such test, or tabular-summary does "
        "not offer it. Table 5 says which.",
        "Python is equal only if every Python package that has the number agrees.",
    )


def tests_pages(
    calls: Calls, lines: Lines, numbers: dict[tuple[str, str], int]
) -> tr.Report:
    d = rows_of(calls, lines, numbers)
    r = tr.Report(d, columns={k: v[0] for k, v in COLUMNS.items()})
    r = page(r, 7, keep_together="block").groups("method", display="column")
    r = r.title(
        "Table 2. Test by test: the call and the number in SAS, R, Python and "
        "tabular-summary",
        f"{len(calls['test'])} tests with the numbers that a reader looks for first. "
        f"All {len(lines)} numbers stand in validation/report.html and report.csv.",
    ).style(part="title", rows=2, bold=False)
    for k, (_, width) in COLUMNS.items():
        r = r.style(columns=k, width=width)
    values = [*SOURCES, "us"]
    r = r.style(columns=values, align="right")
    r = r.style(columns=values, part="header", align="right")
    r = r.style(rows={"grey": True}, columns="test", color=GREY)
    r = r.style(rows={"first": True}, border_top=LIGHT)
    return red(r, d).footnote(
        "SAS manual: as printed. SAS run, R, Python and ours: with more "
        "digits, so that you can round them yourself. none: this program did "
        "not print or does not have the number.",
        "Same? yes: everybody who has the number agrees with us. no (1): the red "
        "number differs from ours, and Table 4 gives reason 1. Lower 95%, upper 95%: "
        "the ends of the 95% interval.",
    )


def weighted_page(lines: Lines) -> tr.Report:
    name = "whas500_survival"
    peto, first = lines[name, "peto"], lines[name, "fleming 1 0"]
    log_rank, late = lines[name, "log-rank in days"], lines[name, "fleming 0 1"]
    data = pd.read_csv(HERE / "sas" / "cache" / f"{name}.csv")
    plot = ts.plot.survival(
        data, time="lenfol", event={"fstat": 1}, by="afb", id="id",
        levels={"afb": {"No atrial fibrillation": 0, "Atrial fibrillation": 1}},
        time_unit="days", show_in="months",
        x_axis={"ticks": "every 12", "label": "Months after the heart attack"},
        y_axis={"label": "Alive (%)"}, legend_numbers=["events"], medians=False,
        size=(9.5, 4.2),
    )  # fmt: skip
    r = paper(tr.figure(plot), 9)
    texts = [
        "Figure 1. What the weighted log-rank tests of Table 2 compare",
        f"{len(data)} people after a heart attack (study WHAS500), with and without "
        "atrial fibrillation. The log-rank test counts every death the same: "
        f"chi-square {log_rank.sas}. A weighted test gives more weight to early or to "
        f"late deaths. Fleming-Harrington (0, 1) looks at late deaths: {late.sas}.",
        "Two tests are called Peto, and they are not the same",
        f"The Peto test of SAS (TEST=PETO) gives {peto.sas}. In R, survdiff with rho = "
        f"1 is also called a test of Peto. It gives {number(first.r, first, 0)}, and "
        f"that is the Fleming-Harrington (1, 0) test of SAS: {first.sas}. "
        f'method="peto" of tabular-summary is the test of SAS: '
        f"{number(peto.ours, peto, 0)}. If you want the number of survdiff, use "
        f'method="fleming-harrington" with rho=1 and gamma=0: '
        f"{number(first.ours, first, 0)}.",
    ]
    r = r.title(*map(said, texts)).style(part="title", rows=[2, 4], bold=False)
    return r.footnote(
        "Why they differ: both weigh a death by the share of people still alive. Peto "
        "counts the deaths of that day in this share, Fleming and Harrington take the "
        "share just before.",
        "The CAMIS page with these tests does not name its data. We found the file in "
        "the public repository of CAMIS. We accepted it because R gives every number "
        "that the page prints for R.",
        "tabular-summary has no MaxCombo test and no modestly weighted test. Table 2 "
        "shows what SAS and R give for them.",
    )


def pilot_page(
    calls: Calls, lines: Lines, numbers: dict[tuple[str, str], int], total: list[Line]
) -> tr.Report:
    body = []
    for block, t in enumerate(calls["pilot"]):
        what, call = wrapped(t["what"], 2.15, 7.5), wrapped(t["ours"], 2.6, 7.5)
        shown = [(k, lines[t["example"], e]) for k, e in t["show"].items()]
        for i in range(max(len(shown), len(what), len(call))):
            row = {"table": t["table"] if i == 0 else "", "first": i == 0 < block}
            row |= {"what": what[i] if i < len(what) else ""}
            row |= {"call": call[i] if i < len(call) else ""}
            row |= dict.fromkeys(("statistic", *SOURCES, "ours", "same", "wrong"), "")
            if i < len(shown):
                label, x = shown[i]
                row |= {"statistic": label.strip(), **beside(x, ANY)}
                row |= {"same": same(x, numbers), "wrong": "|".join(differ(x))}
            body.append(row)
    labels = {
        "table": "Table", "what": "What it shows", "call": "Our call",
        "statistic": "Statistic", "SAS": "Report (SAS)", "SAS run": "SAS run",
        "R": "R", "Python": "Python", "ours": "Ours", "same": "Same?",
    }  # fmt: skip
    c = Counter(x.result("SAS") for x in total)
    tables = len({x.place for x in total})
    d = pd.DataFrame(body)
    r = page(tr.Report(d, columns=labels), 7.5)
    r = r.title(
        "Table 3. The public CDISC pilot study: the printed report against ours",
        "A clinical study that was made public to show how a submission looks. Its "
        f"report was made with SAS. We took {len(total)} numbers from {tables} tables "
        f"of the report: {c[EQUAL]} are equal and {c[DIFFERENT]} differ, with a "
        "reason. This page shows some of them, with a difference of each kind.",
    ).style(part="title", rows=2, bold=False)
    widths = (0.65, 2.15, 2.6, 1.2, 0.72, 0.72, 0.72, 0.72, 0.72, 0.65)
    for k, w in zip(labels, widths, strict=True):
        r = r.style(columns=k, width=w)
    values = [*SOURCES, "ours"]
    r = r.style(columns=values, align="right")
    r = r.style(columns=values, part="header", align="right")
    r = r.style(rows={"first": True}, border_top=LIGHT)
    return red(r, d).footnote(
        "Same? no (1): the red number differs from ours, and Table 4 gives reason 1. "
        "ADAS-Cog, CIBIC+ and NPI-X are scores for memory, for the general state and "
        "for behaviour.",
    )


def number_reasons(lines: list[Line]) -> dict[tuple[str, str], int]:
    """Reason 1, 2, 3: SAS first, and of each program the most frequent first."""
    found = run.reasons(lines)
    order = sorted(found, key=lambda k: (SOURCES.index(k[0]), -len(found[k])))
    return {k: i for i, k in enumerate(order, 1)}


def reasons_page(lines: list[Line], numbers: dict[tuple[str, str], int]) -> tr.Report:
    found = run.reasons(lines)
    body = []
    for (s, reason), i in numbers.items():
        mine = found[s, reason]
        far = max(mine, key=lambda x: run.apart(x, s))
        theirs = {
            "SAS": far.sas or "",
            "SAS run": run.show(far.run),
            "R": run.show(far.r),
            "Python": run.show(
                max(far.python.values(), key=lambda v: abs(v - (far.ours or 0)))
                if far.python
                else None
            ),
        }[s]
        where = Counter(x.example for x in mine)
        body.append(
            {
                "no": i,
                "who": NAMES[s],
                "count": len(mine),
                "why": reason,
                "far": f"{far.example}, {far.element}: {NAMES[s]} {theirs}, "
                f"ours {run.show(far.ours)}",
                "examples": ", ".join(f"{k} ({n})" for k, n in where.items()),
            }
        )
    labels = {
        "no": "Reason", "who": "Who differs", "count": "Numbers", "why": "Why",
        "far": "The largest difference", "examples": "Examples (numbers)",
    }  # fmt: skip
    c = {s: sum(len(m) for (w, _), m in found.items() if w == s) for s in SOURCES}
    r = page(tr.Report(pd.DataFrame(body), columns=labels), 8)
    r = r.title(
        "Table 4. Every kind of difference, and why",
        f"A SAS manual differs from us in {c['SAS']} numbers, our SAS run in "
        f"{c['SAS run']}, R in {c['R']}, a Python package in {c['Python']}. A reason "
        "counts only if we checked it: another program gives our number, SAS itself "
        "gives it with stricter limits, or our formula, changed as the reason says, "
        "gives the number of SAS.",
    ).style(part="title", rows=2, bold=False)
    for k, w in zip(labels, (0.55, 0.7, 0.65, 3.9, 2.4, 2.6), strict=True):
        r = r.style(columns=k, width=w, valign="top")
    r = r.style(rows=lambda d: d.no > 1, border_top=LIGHT)
    return r.footnote(
        "The largest difference is measured as a share of our number. The columns "
        "'ours and SAS', 'ours and SAS run', 'ours and R' and 'ours and Python' of "
        "validation/report.csv say 'different' for each single number.",
    )


def left_out_page(lines: list[Line]) -> tr.Report:
    kinds: list[tuple[str, dict[str, list[Line]]]] = []
    ours: dict[str, list[Line]] = {}
    python: dict[str, list[Line]] = {}
    for x in lines:
        if "ours" in x.why:
            ours.setdefault(x.why["ours"], []).append(x)
        elif not x.python:
            python.setdefault(x.no_python, []).append(x)
    kinds.append(("tabular-summary has no such number, or another formula", ours))
    left = [x for x in lines if "ours" not in x.why]
    of_sas = {
        "No manual prints it, and we did not run it in SAS": [
            x for x in left if x.sas is None and x.run is None
        ],
        "A manual or a report prints it, but we did not run it in SAS": [
            x for x in left if x.sas is not None and x.run is None
        ],
    }
    kinds.append(("No number of SAS", {k: v for k, v in of_sas.items() if v}))
    not_r = [x for x in lines if x.r is None and "ours" not in x.why]
    kinds.append(("No number of R", {"Not calculated in R": not_r} if not_r else {}))
    kinds.append(("No number of a Python package", python))
    body = []
    for title, found in kinds:
        for reason, mine in sorted(found.items(), key=lambda k: -len(k[1])):
            names = sorted({x.example for x in mine})
            text = ", ".join(names) if len(names) < 6 else f"{len(names)} examples"
            if not reason.startswith(PACKAGES):
                reason = reason[0].upper() + reason[1:]
            body.append(
                {"kind": title, "why": reason, "count": len(mine), "where": text}
            )
    labels = {"why": "Why", "count": "Numbers", "where": "Examples"}
    r = page(tr.Report(pd.DataFrame(body), columns=labels), 7)
    r = r.title(
        "Table 5. What we did not compare",
        "An empty place is not a pass. Each one has its reason here.",
    ).style(part="title", rows=2, bold=False)
    r = r.groups("kind", display="row", blank_line=False)
    r = r.style(columns="why", width=6.8).style(columns="count", width=0.8)
    r = r.style(columns="where", width=3.2)
    r = r.style(columns="count", align="right")
    return r.style(columns="count", part="header", align="right")


def limits_page() -> tr.Report:
    fine = "https://docs.astral.sh/uv/"
    body = [
        ("What is not proven", "We ran SAS once, on 29 December 2026, through SAS "
         "OnDemand for Academics. A number that has only a value of a manual "
         "was not in that run. If the manual printed four digits, we cannot check "
         "the fifth."),
        ("", "Most numbers of the pilot study were not run in SAS again. Its data is "
         "fetched and not kept in this repository."),
        ("", "scipy is not independent of us. tabular-summary uses it for the normal, "
         "t, F and chi-square distributions and to look for the best fit. An error "
         "there would stand in both columns. SAS and R do not use scipy."),
        ("", "Some R columns are our own R code, because R has no function for the "
         "number. We wrote both sides, so such a match proves less than one with a "
         "function of R. Table 2 says so in the column R call."),
        ("", "Each test has few examples, some have one. A match shows that the "
         "formula is right for these data. It does not show it for every data set."),
        ("", "Of the pilot study we left out the tables of laboratory means (14-6.01), "
         "of shifts (14-6.05), of vital signs, and the survival figure."),
        ("Run it yourself", "You need no SAS and no R. If you have SAS, the "
         "programs are in validation/sas/programs. Run "
         "macros.sas first, and then any other."),
        ("", "1. Put the folders tabular-report and tabular-summary beside each "
         "other."),
        ("", f"2. Install uv ({fine}). Open a terminal in the folder tabular-summary "
         "and type:  uv sync"),
        ("", "3. Get the data that may not be copied. Type:  uv run python "
         "validation/sas/fetch.py   and then:  uv run python "
         "validation/pilot/fetch.py"),
        ("", "4. Compare. Type:  uv run python validation/run.py    It takes about "
         "half a minute. Read the last line: PASS means that every difference has a "
         "reason."),
        ("", "5. Open validation/report.html in your browser. It has every number."),
        ("", "6. Make this paper again. Type:  uv run python validation/make_pdf.py"),
        ("See it fail", "A check that cannot fail is worth nothing. Open "
         "validation/sas/examples/ttest_two_groups/expected.csv, change one digit and "
         "do step 4 again. You get FAIL and the name of the number. Then change the "
         "digit back."),
    ]  # fmt: skip
    r = page(
        tr.Report(
            pd.DataFrame(body, columns=["head", "text"]),
            columns={"head": "", "text": ""},
        ),
        9,
    )
    r = r.title("What is not proven, and how you run it yourself")
    r = r.page(lines={"header": None})
    r = r.style(columns="head", width=1.7, bold=True, valign="top")
    r = r.style(columns="text", width=9.1, padding={"top": 2, "bottom": 2})
    return r.style(rows=lambda d: d["head"] != "", border_top=LIGHT)


def sources_page(lines: list[Line], calls: Calls) -> tr.Report:
    shown = {t["example"] for t in [*calls["test"], *calls["pilot"]]}
    found: dict[str, list[str]] = {}
    for x in lines:
        # An example can take numbers from a second CAMIS page: its place names it.
        second = re.search(r"\bpage (SAS/\S+\.html)", x.place)
        address = f"https://psiaims.github.io/CAMIS/{second[1]}" if second else x.source
        names = found.setdefault(address, [])
        if x.example not in names:
            names.append(x.example)

    def owner(address: str) -> str:
        for part, name in (
            ("support.sas.com", "Manuals of SAS"),
            ("CAMIS", "CAMIS, a public comparison of SAS, R and Python"),
            ("openpharma", "SAS output in the R package mmrm"),
            ("ethz.ch", "Help pages of R"),
            ("cdisc-org", "CDISC pilot study"),
            ("run of SAS", "Counts from a run of SAS, not from a manual"),
            ("validation/sas/programs", "Our own examples, in this repository"),
        ):
            if part in address:
                return name
        raise SystemExit(f"make_pdf.py does not know whose page this is: {address}")

    order = ("Manuals", "Counts", "CAMIS", "SAS output", "Help", "CDISC", "Our")
    body = [
        {
            "who": owner(a),
            "address": a.removeprefix("https://"),
            "examples": ", ".join(f"{n}*" if n in shown else n for n in names),
        }
        for a, names in found.items()
    ]
    body.sort(
        key=lambda b: (
            next(i for i, w in enumerate(order) if b["who"].startswith(w)),
            b["address"],
        )
    )
    fetch = (HERE / "sas" / "fetch.py").read_text("utf-8")
    data = re.search(r'ADDRESS = "https://([^"]+)"', fetch)
    if data:
        body.append(
            {
                "who": "Data of the heart attack study",
                "address": data[1],
                "examples": "whas500_survival*",
            }
        )
    labels = {"address": "Address (https://)", "examples": "Examples"}
    r = page(tr.Report(pd.DataFrame(body), columns=labels), 7)
    r = r.title(
        "Table 6. Where the published numbers and the data come from",
        "Only data and results were taken, no text and no programs. An example with a "
        "star stands in Table 2 or Table 3.",
    ).style(part="title", rows=2, bold=False)
    r = r.groups("who", display="row", blank_line=False)
    return r.style(columns="address", width=5.0).style(columns="examples", width=5.8)


def read_calls() -> Calls:
    with (HERE / "calls.toml").open("rb") as f:
        return tomllib.load(f)


def main() -> int:
    calls = read_calls()
    groups, problems = run.run_all()
    everything = [x for g in groups.values() for x in g]
    lines = by_name(everything)
    problems += [
        f"{x.example}, {x.element}: somebody differs without a reason"
        for x in everything
        if x.verdict() == DIFFERENT
    ]
    problems += [
        w for w in {x.why.get("ours", "") for x in everything} if "not here" in w
    ]
    problems += problems_of(calls, lines)
    if problems:
        print("\n".join(f"PROBLEM {p}" for p in problems))
        print("No PDF was made")
        return 1
    numbers = number_reasons(everything)
    pilot = groups["The public CDISC pilot study"]
    reports = [
        first_page(lines),
        totals_page(groups, calls),
        tests_pages(calls, lines, numbers),
        weighted_page(lines),
        pilot_page(calls, lines, numbers, pilot),
        reasons_page(everything, numbers),
        left_out_page(everything),
        limits_page(),
        sources_page(everything, calls),
    ]
    tr.save(reports, PDF)
    print(f"{len(calls['test'])} tests, {len(everything)} numbers compared: {PDF}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
