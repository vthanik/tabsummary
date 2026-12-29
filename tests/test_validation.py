"""The comparer of the validation must fail when a number is wrong.

And every published example must agree. ``validation/run.py`` makes the report.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parents[1] / "validation"
spec = importlib.util.spec_from_file_location("validation_run", FOLDER / "run.py")
assert spec is not None and spec.loader is not None
run = importlib.util.module_from_spec(spec)
sys.modules["validation_run"] = run  # The dataclasses look for their module here.
spec.loader.exec_module(run)

ELEMENTS = {"mean": ("18.2", 1), "p": ("0.0417", 4)}
R = {"mean": 18.2146, "p": 0.04171}


def compare(ours, printed=ELEMENTS, r=R, python=None, **more):
    """One example with two numbers, compared as run.py does it."""
    lines, problems = run.join(
        [
            {"element": k, "value": v, "decimals": str(n), "place": "Output 1"}
            for k, (v, n) in printed.items()
        ],
        ours,
        more.get("not_compared", {}),
        {k: {"value": str(v), "from": "R", "tolerance": "1e-06"} for k, v in r.items()},
        python or {},
        more.get("differences", {}),
        more.get("proofs", {}),
        "example",
        "TTEST",
        "a manual",
        more.get("not_available"),
        {
            k: {"value": str(v), "strict": str(strict or ""), "place": "TTests; Probt"}
            for k, (v, strict) in more.get("sas_run", {}).items()
        },
    )
    return {x.element: x for x in lines}, problems


def verdicts(*args, **more):
    lines, problems = compare(*args, **more)
    return {k: x.verdict() for k, x in lines.items()}, problems


def test_the_right_numbers_are_equal():
    found, problems = verdicts(R, python={"scipy 1": R})
    assert found == {"mean": "equal", "p": "equal"}
    assert problems == []


@pytest.mark.parametrize("wrong", [0.04181, 0.0416, -0.04171, math.nan, None])
def test_a_wrong_digit_is_different(wrong):
    # Without R, so that only the printed digits of SAS can say it.
    found, _ = verdicts({**R, "p": wrong}, r={})
    assert found == {"mean": "equal", "p": "different"}


@pytest.mark.parametrize("source", ["R", "Python"])
def test_r_and_python_are_compared_with_more_digits_than_sas_prints(source):
    near = {**R, "p": 0.04172}  # SAS prints 0.0417 for both.
    others = {"r": near} if source == "R" else {"r": {}, "python": {"scipy 1": near}}
    lines, _ = compare(R, **others)
    assert lines["p"].result("SAS") == "equal"
    assert lines["p"].result(source) == "different"
    assert lines["p"].verdict() == "different"


def test_a_run_of_sas_is_compared_with_more_digits_than_a_manual_prints():
    far = {"mean": (R["mean"], None), "p": (0.04172, None)}
    lines, problems = compare(R, r={}, sas_run=far)
    assert problems == []
    assert [lines["p"].result(s) for s in run.SOURCES[:2]] == ["equal", "different"]
    assert lines["p"].verdict() == "different"
    lines, _ = compare(R, r={}, sas_run={"p": (0.04171, None)})
    assert lines["p"].result("SAS run") == lines["p"].verdict() == "equal"
    assert lines["mean"].result("SAS run") == "not compared"


def test_a_number_that_only_a_run_of_sas_has_is_compared():
    lines, problems = compare({"p": 1.0}, printed={}, r={}, sas_run={"p": (1.0, None)})
    assert (lines["p"].verdict(), problems) == ("equal", [])
    lines, _ = compare({"p": 1.0}, printed={}, r={}, sas_run={"p": (1.1, None)})
    assert lines["p"].verdict() == "different"
    _, problems = compare({}, printed={}, r={}, sas_run={"p": (1.0, None)})
    assert problems == ["example: we give no number for 'p'"]


def test_stricter_limits_in_sas_explain_a_difference_only_if_they_give_our_number():
    def told(strict, manual=ELEMENTS):
        lines, _ = compare(
            WRONG_P, printed=manual, r={}, sas_run={"p": (0.04171, strict)}
        )
        return lines["p"]

    x = told(0.04185)
    assert x.verdict() == "equal"
    # Both the manual and the run are still counted, and shown, as different.
    assert x.result("SAS") == x.result("SAS run") == "different"
    assert set(x.why) == {"SAS", "SAS run"}
    assert told(0.04175).verdict() == told(None).verdict() == "different"
    # The manual printed what the run does not give: nobody has explained that.
    x = told(0.04185, {**ELEMENTS, "p": ("0.0415", 4)})
    assert (x.verdict(), set(x.why)) == ("different", {"SAS run"})


def test_one_of_two_python_packages_is_enough_to_differ():
    lines, _ = compare(R, python={"scipy 1": R, "statsmodels 1": {"p": 0.05}})
    assert lines["p"].result("Python") == "different"


def test_a_missing_number_is_a_problem():
    _, problems = verdicts({"mean": R["mean"]})
    assert problems == ["example: we give no number for 'p'"]


def test_a_number_with_a_wrong_name_is_a_problem():
    _, problems = verdicts({"mean": R["mean"], "p value": R["p"]})
    assert problems == [
        "example: nobody else has the number 'p value'",
        "example: we give no number for 'p'",
    ]


def test_a_wrong_name_of_a_python_package_is_a_problem():
    _, problems = verdicts(R, python={"scipy 1": {"median": 18.0}})
    assert problems == ["example: nobody else has the number 'median'"]


def test_a_number_that_stands_twice_is_a_problem():
    row = {"element": "p", "value": "0.0417", "decimals": "4", "place": ""}
    _, problems = run.join([row, row], {"p": R["p"]}, {}, {}, {}, {}, {}, "e", "T", "")
    assert problems == ["e: 'p' stands 2 times in expected.csv"]


@pytest.mark.parametrize(
    ("printed", "decimals", "ours", "same"),
    [
        ("<.0001", 4, 0.00009, True),
        ("<.0001", 4, 0.0001, False),
        ("<.0001", 4, -0.00009, False),
        (">0.99", 2, 0.995, True),
        (">0.99", 2, 0.98, False),
        (">0.99", 2, 1.01, False),
        ("2.5", 1, 2.55, True),  # Half a digit away: rounding up or down is allowed.
        ("2.5", 1, 2.551, False),
        ("120", 0, 120.4, True),
        ("120", 0, 121.0, False),
    ],
)
def test_as_printed(printed, decimals, ours, same):
    assert run.as_printed(printed, decimals, ours) is same


def test_near_zero_needs_an_absolute_limit():
    assert run.near(0.0, 1e-10)
    assert not run.near(0.0, 1e-8)
    assert not run.near(1.0, 1.00001)


WRONG_P = {**R, "p": 0.04185}


def test_a_proof_counts_only_if_it_gives_the_printed_digits():
    def told(low, high):
        proof = {("example", "p"): run.Proof("SAS stops at step 2", low, high)}
        return verdicts(WRONG_P, r={}, proofs=proof)[0]["p"]

    assert told(0.04172, 0.04172) == "equal"
    assert told(0.0415, 0.0418) == "equal"  # A range that holds the printed number.
    assert told(0.04185, 0.04185) == "different"
    assert told(0.0415, 0.0416) == "different"


def test_a_reason_counts_only_if_somebody_else_equals_us():
    reason = {("example", "p", "SAS"): "SAS rounds two times"}
    alone, _ = verdicts(WRONG_P, r={}, differences=reason)
    assert alone["p"] == "different"
    lines, _ = compare(WRONG_P, r=WRONG_P, differences=reason)
    assert lines["p"].verdict() == "equal"
    # It is still counted, and shown, as a difference with SAS.
    assert lines["p"].result("SAS") == "different"
    assert lines["p"].why == {"SAS": "SAS rounds two times"}


def test_a_reason_for_one_source_does_not_excuse_another():
    reason = {("example", "p", "SAS"): "SAS rounds two times"}
    found, _ = verdicts(
        WRONG_P, r=R, python={"scipy 1": WRONG_P}, differences=reason
    )  # R differs too, and nobody explained that.
    assert found["p"] == "different"


def test_what_is_left_out_is_never_equal():
    left_out = {"p": "SAS uses another method here"}
    lines, problems = compare({"mean": R["mean"]}, not_compared=left_out)
    assert problems == []
    assert lines["p"].verdict() == "not compared"
    assert lines["p"].why["ours"] == left_out["p"]


def test_an_empty_python_cell_says_why():
    lines, _ = compare(R, not_available={"p*": "scipy has no such test"})
    assert lines["p"].no_python == "scipy has no such test"
    assert "scipy has no such test" in run.cell_python(lines["p"])


def example(root, ours, data="x\n1\n3\n"):
    """A folder of examples as in validation/sas, with one example: a mean."""
    folder = root / "examples" / "small"
    folder.mkdir(parents=True)
    (root / "ours").mkdir()
    (root / "ours" / "numbers.py").write_text(ours)
    (folder / "about.csv").write_text("example,procedure,source\nsmall,MEANS,x\n")
    (folder / "expected.csv").write_text(
        "element,value,decimals,place\nmean,2.0,1,Output 1\n"
    )
    if data:
        (folder / "data.csv").write_text(data)
    return run.run_examples(root)


def test_a_folder_of_examples_is_calculated(tmp_path):
    lines, problems = example(
        tmp_path, "def small(d):\n    return {'mean': d.x.mean()}"
    )
    assert [x.verdict() for x in lines] == ["equal"]
    assert problems == []


def test_a_run_of_sas_needs_its_example(tmp_path):
    (tmp_path / "sas_run.csv").write_text(
        "example,element,value,strict,place\nsmall,mean,2.5,,Summary\nsmal,p,1,,x\n"
    )
    lines, problems = example(
        tmp_path, "def small(d):\n    return {'mean': d.x.mean()}"
    )
    assert (lines[0].run, lines[0].verdict()) == (2.5, "different")
    assert problems == ["smal: stands in sas_run.csv, but there is no such example"]


def test_every_run_of_sas_has_its_program():
    for path in (FOLDER / "runs" / "examples").glob("*/about.csv"):
        source = run.rows(path)[0]["source"]
        assert (FOLDER.parent / source).is_file(), source


def test_a_calculation_that_stops_is_a_problem(tmp_path):
    lines, problems = example(tmp_path, "def small(d):\n    return {'mean': 1 / 0}")
    assert len(problems) == 1
    assert "ZeroDivisionError" in problems[0]
    assert [x.verdict() for x in lines] == ["not compared"]


def test_an_example_without_a_calculation_is_a_problem(tmp_path):
    _, problems = example(tmp_path, "def other(d):\n    return {}")
    assert problems == ["small: no calculation is written"]


def test_an_example_without_its_data_says_so(tmp_path):
    lines, problems = example(tmp_path, "def small(d):\n    return {}", data="")
    assert problems == []
    assert lines[0].verdict() == "not compared"
    assert "fetch.py" in lines[0].why["ours"]


@pytest.mark.parametrize("wrong", [False, True])
def test_the_program_ends_with_1_when_a_number_is_wrong(
    wrong, tmp_path, monkeypatch, capsys
):
    example(
        tmp_path / "sas", f"def small(d):\n    return {{'mean': {9 if wrong else 2}}}"
    )
    monkeypatch.setattr(run, "HERE", tmp_path)
    assert run.main(["--without-tests"]) == int(wrong)
    said = capsys.readouterr().out
    assert f"VALIDATION RESULT: {'FAIL' if wrong else 'PASS'}" in said
    assert ("DIFFERENT small: mean" in said) is wrong
    report = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert ("nobody has explained" in report) is wrong


@pytest.mark.parametrize("folder", ["sas", "r", "pilot", "runs"])
def test_the_published_examples_agree(folder):
    pytest.importorskip("statsmodels")
    pytest.importorskip("lifelines")
    lines, problems = run.run_examples(FOLDER / folder)
    assert problems == []
    assert [
        f"{x.example}: {x.element}" for x in lines if x.verdict() == "different"
    ] == []
    if folder != "pilot":  # Its data are not part of this repository.
        compared = [x for x in lines if x.verdict() == "equal"]
        # The folder runs also keeps numbers of SAS that this package does not have.
        assert len(compared) > (0.75 if folder == "runs" else 0.9) * len(lines)


# how-we-validate.pdf


@pytest.fixture(scope="module")
def pdf():
    """make_pdf.py, what calls.toml shows, and every number by its name."""
    for name in ("statsmodels", "lifelines", "tabular_report"):
        pytest.importorskip(name)
    if not all(
        (FOLDER / p / "cache" / f"{f}.csv").exists()
        for p, f in (("sas", "whas500_survival"), ("pilot", "pilot_adas"))
    ):
        pytest.skip("The data are not here. Run the two files fetch.py")
    spec = importlib.util.spec_from_file_location("make_pdf", FOLDER / "make_pdf.py")
    assert spec is not None and spec.loader is not None
    make = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(make)
    groups, problems = make.run.run_all()
    assert problems == []
    lines = make.by_name([x for g in groups.values() for x in g])
    return make, make.read_calls(), lines


def test_every_number_and_every_call_of_the_pdf_is_there(pdf):
    make, calls, lines = pdf
    assert make.problems_of(calls, lines) == []


def test_the_pdf_stops_if_something_that_it_shows_is_missing(pdf):
    make, calls, lines = pdf
    test = next(t for t in calls["test"] if t["example"] == "ttest_paired")
    pilot = calls["pilot"][0]

    def problems(changed, lines=lines):
        return make.problems_of({"test": [changed]}, lines)

    assert problems(test) == problems(pilot) == []
    fewer = {k: x for k, x in lines.items() if k != ("ttest_paired", "p")}
    assert "there is no 'p'" in problems(test, fewer)[0]
    fewer = {k: x for k, x in lines.items() if k[0] != pilot["example"]}
    assert len(problems(pilot, fewer)) == len(pilot["show"])
    # A call of a function that no script uses, a package that gave no number, and a
    # program that has a number although the list says none.
    assert problems(test | {"ours": "ts.stat.other_test(x)"})
    assert problems(test | {"r": "other.test(x)"})
    assert problems(test | {"python": "lifelines: ttest_rel(x, y)"})
    assert problems(test | {"sas": "none"})
    gone = lines["ttest_paired", "p"]
    empty = run.Line(gone.example, gone.procedure, "p", sas=gone.sas, ours=gone.ours)
    assert "no number of r" in problems(test, lines | {("ttest_paired", "p"): empty})[0]


def test_a_difference_is_shown_as_a_difference(pdf):
    make, _, _ = pdf
    # The first digit that differs is the fifth. Fewer digits would hide it.
    x = make.Line("e", "TTEST", "p", "0.12", 2, r=0.123460, ours=0.123456)
    x.why["R"] = "another formula"
    assert make.beside(x, "")["R"] != make.beside(x, "")["ours"]
    assert make.same(x, {("R", "another formula"): 4}) == "no (4)"
    x.r = x.ours
    assert make.same(x, {}) == "yes"
    x.why["ours"] = "This package has no such test"
    assert make.same(x, {}) == "none"


def test_the_pdf_prints_the_numbers_of_the_report(pdf):
    """The cells of the program, the file report.csv, and the text of the PDF itself."""
    pdfium = pytest.importorskip("pypdfium2")
    make, calls, lines = pdf
    report = {(r["example"], r["element"]): r for r in run.rows(FOLDER / "report.csv")}
    assert len(report) == len(lines)
    document = pdfium.PdfDocument(FOLDER / "how-we-validate.pdf")
    text = "\n".join(p.get_textpage().get_text_range() for p in document)
    # The second page of an example, named only in the column place.
    assert "CAMIS/SAS/weighted_logrank_test.html" in text
    numbers = make.number_reasons([*lines.values()])
    table = make.rows_of(calls, lines, numbers)
    table = table[table.statistic != ""]
    shown = [(t["example"], e) for t in calls["test"] for e in t["show"].values()]
    assert len(table) == len(shown) > 300

    def is_rounded(printed, exact):
        digits, _, power = printed.partition("e")
        last = 10.0 ** (int(power or 0) - len(digits.partition(".")[2]))
        return abs(float(printed) - float(exact)) <= 0.50001 * last

    for key, row in zip(shown, table.to_dict("records"), strict=True):
        kept = report[key]
        cells = {"SAS": "SAS manual", "SAS run": "SAS run", "R": "R", "us": "ours"}
        for name, cell in cells.items():
            if row[name] == "none":
                assert kept[cell] == "" or kept[cell].startswith("not available")
            elif name == "SAS":
                assert row[name] == kept[cell], key
            else:
                assert is_rounded(row[name], kept[cell]), key
        python = [v.split(" (")[0] for v in kept["Python"].split("; ")]
        if row["Python"] == "none":
            assert kept["Python"].startswith("not available"), key
        else:
            assert any(is_rounded(row["Python"], v) for v in python), key
        results = [kept[f"ours and {s}"] for s in run.SOURCES]
        said = "yes" if "equal" in results else "none"
        assert row["same"].startswith("no (" if "different" in results else said), key
        # If this fails, run validation/make_pdf.py again.
        cells = [row[k] for k in (*run.SOURCES, "us", "same")]
        assert " ".join(cells) in text, (key, cells)
