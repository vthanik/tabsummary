"""Reads the printed numbers out of the study report, once.

    pdftotext -layout cdiscpilot01.pdf csr.txt
    python validation/pilot/read_report.py csr.txt

It writes pilot/examples/<name>/{about,expected}.csv, and data.csv for the two
examples that begin with printed counts. No number comes from this package.
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = "https://github.com/cdisc-org/sdtm-adam-pilot-project"
ARMS = ("placebo", "low", "high")
FOUR = (*ARMS, "total")
NUMBER = r"-?\d+(?:\.\d+)?"
Rows = list[tuple[str, str, str]]


def digits(value: str) -> int:
    return len(value.partition(".")[2])


def pages(text: str, table: str, word: str = "Table") -> list[list[str]]:
    """The lines of each page of a table, from its number to its source line."""
    out = []
    for m in re.finditer(rf"^ *{word} {re.escape(table)} *$", text, re.M):
        out.append(text[m.end() : text.index("Source:", m.end())].splitlines())
    return out


def write(name: str, procedure: str, what: str, table: str, rows: Rows) -> Path:
    folder = HERE / "examples" / name
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "about.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["example", "procedure", "what", "source", "place"])
        w.writerow([name, procedure, what, SOURCE, f"Table {table}"])
    with (folder / "expected.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["element", "value", "decimals", "place"])
        for element, value, place in rows:
            w.writerow([element, value, digits(value), f"Table {place}"])
    print(f"{name}: {len(rows)} numbers")
    return folder


def shares(line: str) -> list[str]:
    """The percents of a line, "" for a plain 0, without "<1"."""
    found = re.findall(r"\d+ *\( *(<?\d+(?:\.\d+)?)%\)|(?<=\s)0(?=\s|$)", line)
    return ["" if v.startswith("<") else v for v in found]


def percents(rows: Rows, name: str, line: str, place: str, arms: tuple) -> None:
    for arm, v in zip(arms, shares(line), strict=False):
        if v:
            rows.append((f"{name}: {arm} percent", v, place))


def last_p(line: str) -> str | None:
    m = re.search(r"(?<!\S)(<?[01]?\.\d{3,4})\s*$", line)
    return m[1] if m else None


def disposition(text: str) -> None:
    rows: Rows = []
    for line in pages(text, "14-1.01")[0]:
        for name in ("Efficacy", "Complete Week 24"):
            if line.strip().startswith(name):
                percents(rows, name, line, "14-1.01", FOUR)
    for line in pages(text, "14-1.02")[0]:
        name = re.split(r" {2,}|\[", line.strip())[0]
        if name in ("Adverse Event", "Lack of Efficacy", "Completed Week 24"):
            if name != "Completed Week 24":
                percents(rows, name, line, "14-1.02", FOUR)
            rows.append((f"{name}: p", str(last_p(line)), "14-1.02"))
    write("pilot_disposition", "14-1 Subjects", "Who stopped early", "14-1.02", rows)


def demographics(text: str) -> None:
    rows: Rows = []
    heads = (
        "Age (y)", "Sex", "Race (Origin)", "MMSE", "Duration of disease",
        "Years of education", "Baseline weight(kg)", "Baseline height(cm)",
        "Baseline BMI",
    )  # fmt: skip
    head, place = "", "14-2.01"
    for page in pages(text, place):
        for line in page:
            s = line.strip()
            new = next((h for h in heads if s.startswith(h)), None)
            head = new or head
            if new:
                rows.append((f"{head}: p", str(last_p(line)), place))
                for arm, v in zip(FOUR, re.findall(r"\b\d+\b", s.split(" n ")[1]),
                                  strict=False):  # fmt: skip
                    if new not in ("Sex", "Race (Origin)"):
                        rows.append((f"{head}: {arm} n", v, place))
                continue
            m = re.match(r"(Mean|SD|Median|Min|Max) +(.*)", s)
            if m:
                for arm, v in zip(FOUR, m[2].split(), strict=False):
                    rows.append((f"{head}: {arm} {m[1].lower()}", v, place))
            elif "%)" in s:
                name = f"{head} {re.split(r' {2,}', s)[0]}"
                percents(rows, name, line, place, FOUR)
                if p := last_p(line):
                    rows.append((f"{name}: p", p, place))
    write("pilot_demographics", "14-2 Demographics", "Who took part", place, rows)


def model_table(text: str, place: str, label: str) -> Rows:
    """An analysis of covariance: numbers for each arm, then the comparisons."""
    rows: Rows = []
    block = ""
    pair = ("low - placebo", "high - placebo")
    for line in pages(text, place)[0]:
        s = line.strip()
        if s in ("Baseline", "Change from Baseline") or re.match(
            r"(Week \d+|Mean of Weeks.*)$", s
        ):
            block = "baseline" if s == "Baseline" else "change"
            block = "value" if s.startswith(("Week", "Mean of")) else block
        elif block and re.match(r"n +\d", s):
            for arm, v in zip(ARMS, re.findall(r"\d+", s), strict=True):
                rows.append((f"{label} {block}: {arm} n", v, place))
        elif block and s.startswith("Mean (SD)"):
            found = re.findall(rf"({NUMBER}) \(({NUMBER})\)", s)
            for arm, (mean, sd) in zip(ARMS, found, strict=True):
                rows.append((f"{label} {block}: {arm} mean", mean, place))
                rows.append((f"{label} {block}: {arm} sd", sd, place))
        elif block and s.startswith("Median"):
            found = re.findall(rf"({NUMBER}) \(({NUMBER});({NUMBER})\)", s)
            for arm, values in zip(ARMS, found, strict=True):
                for word, v in zip(("median", "min", "max"), values, strict=True):
                    rows.append((f"{label} {block}: {arm} {word}", v, place))
        elif s.startswith("p-value(Dose"):
            rows.append((f"{label}: dose p", str(last_p(line)), place))
        elif s.startswith("p-value(Xan"):
            if "High" in s:
                pair = ("high - low",)
            values = re.findall(r"0\.\d{3}", s)
            rows += [
                (f"{label}: {n} p", v, place) for n, v in zip(pair, values, strict=True)
            ]
        elif s.startswith("Diff of LS"):
            found = re.findall(rf"({NUMBER}) \(({NUMBER})\)", s)
            for n, (value, se) in zip(pair, found, strict=True):
                rows += [(f"{label}: {n}", value, place)]
                rows += [(f"{label}: {n} se", se, place)]
        elif s.startswith("95% CI"):
            found = re.findall(rf"\(({NUMBER});({NUMBER})\)", s)
            for n, (low, high) in zip(pair, found, strict=True):
                rows += [(f"{label}: {n} low", low, place)]
                rows += [(f"{label}: {n} high", high, place)]
        elif s.startswith("LS Means (SE)"):
            found = re.findall(rf"({NUMBER}) \(({NUMBER})\)", s)
            for arm, (value, se) in zip(ARMS, found, strict=True):
                rows += [(f"{label}: {arm} mean", value, place)]
                rows += [(f"{label}: {arm} mean se", se, place)]
    return rows


EFFECTS = {
    "TRTPN": "arm", "SITEGRP": "site", "AWEEK": "visit", "AWEEK*TRTPN": "arm*visit",
    "BASE": "baseline", "BASE*AWEEK": "baseline*visit",
}  # fmt: skip


def mixed_output(text: str) -> Rows:
    """Behind table 14-3.11 stands the output of PROC MIXED, with all its digits."""
    place, rows = "14-3.11", []
    for line in [x for page in pages(text, place, "Supporting Table") for x in page]:
        s, cells = line.strip(), line.split()
        if s.startswith("2 ") and len(cells) == 4 and "." in cells[2]:
            rows.append(("-2 log likelihood", cells[2], place))
        elif s.startswith("UN("):
            rows.append((f"covariance {cells[0][3]}{cells[0][5]}", cells[2], place))
        elif s.startswith("AIC "):
            rows.append(("AIC", cells[-1], place))
        elif s.startswith("BIC "):
            rows.append(("BIC", cells[-1], place))
        elif s.startswith("5 ") and cells[-1] == "<.0001":
            rows.append(("test of the covariance", cells[1], place))
            rows.append(("test of the covariance p", cells[2], place))
        elif cells and cells[0] in EFFECTS and len(cells) == 5:
            name = f"type III {{}} {EFFECTS[cells[0]]}"
            for word, v in zip(("df", "df2", "F", "p"), cells[1:], strict=True):
                rows.append((name.format(word), v, place))
        elif cells and cells[0] == "TRTPN" and len(cells) in (9, 10):
            arms = [ARMS[int(c)] for c in cells[1 : len(cells) - 7]]
            name = " - ".join(arms) + (" mean" if len(arms) == 1 else "")
            words = ("", " se", " t", " p", "", " low", " high")
            for word, v in zip(words, cells[-7:], strict=True):
                if v != "0.05":
                    rows.append((name + word, v, place))
    return rows


def efficacy(text: str) -> None:
    rows: Rows = []
    for place, label in (
        ("14-3.01", "week 24"), ("14-3.03", "week 8"), ("14-3.05", "week 16"),
        ("14-3.07", "completers"), ("14-3.08", "men"), ("14-3.09", "women"),
    ):  # fmt: skip
        rows += model_table(text, place, label)
    what = "Change of ADAS-Cog (11), analysis of covariance"
    write("pilot_adas", "14-3 Efficacy", what, "14-3.01", rows)
    rows = []
    for place, label in (
        ("14-3.02", "week 24"), ("14-3.04", "week 8"), ("14-3.06", "week 16"),
    ):  # fmt: skip
        rows += model_table(text, place, label)
    what = "CIBIC+, analysis of covariance"
    write("pilot_cibic", "14-3 Efficacy", what, "14-3.02", rows)
    rows = model_table(text, "14-3.12", "npi-x")
    what = "Mean NPI-X of weeks 4 to 24, analysis of covariance"
    write("pilot_npix", "14-3 Efficacy", what, "14-3.12", rows)
    rows = mixed_output(text)
    what = "Change of ADAS-Cog (11), model of repeated visits"
    write("pilot_adas_mmrm", "14-3 Efficacy", what, "14-3.11", rows)
    rows, week = [], ""
    for line in pages(text, "14-3.13")[0]:
        s = line.strip()
        if m := re.match(r"Week (\d+) +n ", s):
            week = f"week {m[1]}"
            rows.append((f"{week}: p", str(last_p(line)), "14-3.13"))
        elif week and "%)" in s:
            name = f"{week} {re.split(r' {2,}', s)[0]}"
            percents(rows, name, line, "14-3.13", ARMS)
    what = "CIBIC+ in categories, CMH test within sites"
    write("pilot_cibic_cmh", "14-3 Efficacy", what, "14-3.13", rows)


def adverse_events(text: str) -> None:
    rows: Rows = []
    for place, start in (("14-5.01", ""), ("14-5.02", "serious ")):
        lines = [x for page in pages(text, place) for x in [*page, "Note:"]]
        for k, line in enumerate(lines):
            body = re.match(
                r"( *)([A-Z].*?) {2,}(?=0 |\d+ \()(.*?)((?:>?0\.\d+\*? *){1,2})$", line
            )
            if not body:
                continue
            name = body[2]
            # A long name goes on in the next line, which has no number.
            for more in lines[k + 1 :]:
                if not more.strip() or re.search(r"\d|Note:", more):
                    break
                if len(more) - len(more.lstrip()) > 3:
                    break
                name += " " + more.strip()
            kind = "term" if len(body[1]) >= 1 else "class"
            name = f"{start}{kind} {name}"
            cells = re.findall(
                r"(\d+) \( *([\d.]+)%\) \[\d+\]|(?<!\S)(0)(?!\S)", body[3]
            )
            for arm, (_, share, _) in zip(ARMS, cells, strict=True):
                if share:
                    rows.append((f"{name}: {arm} percent", share, place))
            p = [v.strip("* ") for v in body[4].split()]
            zero = [c[2] == "0" for c in cells]
            if len(p) == 2:
                rows += [(f"{name}: low p", p[0], place)]
                rows += [(f"{name}: high p", p[1], place)]
            else:  # One of the two pairs has no event at all, so no p-value.
                arm = "high" if zero[1] else "low"
                rows += [(f"{name}: {arm} p", p[0], place)]
    what = "Subjects with an adverse event, Fisher's exact test"
    write("pilot_adverse_events", "14-5 Adverse events", what, "14-5.01", rows)


def laboratory(text: str) -> None:
    """The report prints the counts, so these tests begin with printed counts."""
    rows: Rows = []
    data: list[list[str | int]] = []
    for place, start in (("14-6.02", "range"), ("14-6.03", "change")):
        for page in pages(text, place):
            for k, line in enumerate(page):
                p = last_p(line)
                cells = re.findall(r"(\d+)\( *\d+%\)|(?<!\S)(0)(?!\S)", line)
                if not p or len(cells) != 9:
                    continue
                name = re.split(r" {2,}", line.strip())[0]
                for more in page[k + 1 :]:
                    if not more.strip() or re.search(r"\d|:", more):
                        break
                    name += " " + more.strip()
                counts = [int(a or b) for a, b in cells]
                rows.append((f"{start} {name}: p", p, place))
                for arm, i in zip(ARMS, (0, 3, 6), strict=True):
                    data.append([f"{start} {name}", arm, *counts[i : i + 3]])
    what = "Low, normal and high laboratory values, Fisher's exact test"
    folder = write("pilot_lab_ranges", "14-6 Laboratory", what, "14-6.02", rows)
    with (folder / "data.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["test", "arm", "low", "normal", "high"])
        w.writerows(data)


def main() -> None:
    text = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace")
    text = text[text.index("Summary of Populations") - 400 :]
    disposition(text)
    demographics(text)
    efficacy(text)
    adverse_events(text)
    laboratory(text)


if __name__ == "__main__":
    main()
