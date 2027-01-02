"""``ts.describe(...).save()``: as the screen, without values of ids and free text."""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import polars as pl
import pytest
import tabreport as tr

import tabsummary as ts

N = 24
SECRET = [f"Seen by doctor {chr(65 + i)}, feels unwell" for i in range(N)]
DATA = pd.DataFrame(
    {
        "USUBJID": [f"01-{701 + i}" for i in range(N)],
        "patient_no": [5000 + 7 * i for i in range(N)],
        "sex": ["F"] * 15 + ["M"] * 9,
        "age": [30 + i for i in range(N - 1)] + [None],
        "grade": [1, 2, 2, 3] * 6,
        "comment": SECRET,
        "start": pd.date_range("2024-01-01", periods=N),
    }
)
LABELS = {"sex": "Sex", "age": "Age (years)"}


def told(given: Any, **words: Any) -> pd.DataFrame:
    frame = tr.Report(given).frame
    return frame if isinstance(frame, pd.DataFrame) else frame.to_pandas()


def rows(given: Any, name: str) -> dict[str, list[str]]:
    """The rows of one column of the data: statistic, and the values beside it."""
    said = given.__tabreport__()
    frame = said["data"]
    own = frame[frame["column"] == name]
    values = [k for k in frame.columns if k.startswith("value")]
    return {r["statistic"]: [r[k] for k in values] for _, r in own.iterrows()}


def test_every_column_has_its_statistics() -> None:
    out = ts.describe(DATA, labels=LABELS)
    ages = [*range(30, 53)]
    assert rows(out, "age") == {
        "n": ["23"],
        "missing": ["1 (4.2%)"],
        "mean (SD)": ["41.0 (6.78)"],
        "min, median, max": ["30, 41, 52"],
        "Q1, Q3": ["35, 47"],
        "distinct values": ["23"],
    }
    assert sum(ages) / len(ages) == 41
    assert rows(out, "sex") == {
        "n": ["24"], "missing": ["0"], "F": ["15 (62.5%)"], "M": ["9 (37.5%)"],
    }  # fmt: skip
    assert rows(out, "grade")["2"] == ["12 (50.0%)"]
    assert rows(out, "start")["first, last"] == ["2024-01-01, 2024-01-24"]
    text = str(tr.Report(out))
    assert "Age (years)" in text and "24 rows, 7 variables" in text
    assert "\nVariable " in text


@pytest.mark.parametrize("name", ["USUBJID", "patient_no", "comment"])
def test_an_id_and_free_text_show_no_value(name: str) -> None:
    for out in (ts.describe(DATA), ts.describe(DATA, name)):
        assert rows(out, name) == {"n": ["24"], "missing": ["0"],
                                   "distinct values": ["24"]}  # fmt: skip


def secrets(data: pd.DataFrame) -> list[str]:
    names = ("USUBJID", "patient_no", "comment")
    return [str(x) for name in names if name in data for x in data[name].dropna()]


@pytest.mark.parametrize("kind", ["html", "rtf", "md", "tex"])
def test_no_value_of_them_stands_in_the_file(tmp_path: Path, kind: str) -> None:
    many = pd.concat([DATA, DATA, DATA.head(3)])  # one row for each visit
    odd = many.assign(comment=[*many["comment"][:-1], "SEEN BY doctor A, feels unwell"])
    for data in (DATA, many, odd, DATA.head(5)):
        for out in (ts.describe(data), ts.describe(data, *data.columns),
                    ts.describe(data, by="sex")):  # fmt: skip
            file = tmp_path / f"overview.{kind}"
            out.save(file)
            text = file.read_text()
            assert "distinct values" in text
            assert not [x for x in secrets(data) if x in text or x[:20] in text]


def test_an_excel_file(tmp_path: Path) -> None:
    out = ts.describe(DATA, labels=LABELS)
    assert out.save(tmp_path / "overview.xlsx", tmp_path / "overview.docx") is out
    for file in ("overview.xlsx", "overview.docx"):
        with zipfile.ZipFile(tmp_path / file) as parts:
            text = "".join(parts.read(name).decode("utf8", "ignore") for name in
                           parts.namelist() if name.endswith(".xml"))  # fmt: skip
        assert "USUBJID" in text and "Age (years)" in text
        assert not [x for x in secrets(DATA) if f">{x}<" in text]


HIDDEN = ["n", "missing", "distinct values"]


@pytest.mark.parametrize(
    "name",
    [
        "SUBJID", "subject", "Patient ID", "patient_no", "id", "PATID", "pat_id",
        "record_id", "pid", "subject_key", "RANDNO", "patnr", "participant_code",
        "ID_patient", "study_id", "case no", "recordId", "Name", "patient name",
        "surname", "e-mail",
    ],
)  # fmt: skip
def test_few_subjects_with_an_id_in_many_rows(name: str) -> None:
    """The name says who it is, also where each of 5 subjects has 4 rows."""
    data = pd.DataFrame({name: [1, 2, 3, 4, 5] * 4, "term": ["Rash"] * 20})
    for own in (data, data.astype({name: str})):
        assert [*rows(ts.describe(own), name)] == HIDDEN
        with pytest.raises(ts.InputError, match="by="):
            tr.Report(ts.describe(own, "term", by=name))


SIX = pd.DataFrame(
    {
        "label": [f"01-{i}" for i in range(6)],
        "MRN": [1000003, 4711999, 2345678, 9000001, 5555555, 7654321],
        "donorid": [17, 4, 99, 23, 56, 31],
        "age": [34, 71, 58, 45, 62, 29],
        "children": [0, 3, 1, 2, 5, 4],
        "platelets": [210000, 155000, 320000, 289000, 401000, 178000],
        "weight": [60123.5, 71000.25, 58000.5, 92000.75, 66000.5, 80000.25],
    }
)
MANY = pd.DataFrame({k: [x + 10 * i if k != "label" else f"{x}{i}" for i in range(3)
                         for x in v] * 4 for k, v in SIX.items()})  # fmt: skip


@pytest.mark.parametrize("name", ["label", "MRN", "donorid"])
def test_an_id_by_its_values(name: str) -> None:
    """Every row another value, or 18 subjects with 4 visits each."""
    for data, count in ((SIX, "6"), (MANY, "18")):
        for own in (data, data.assign(**{name: [*data[name][:-1], None]})):
            found = rows(ts.describe(own), name)
            assert [*found] == HIDDEN and found["distinct values"][0] in (count, "5")


def test_a_code_for_no_value_does_not_show_the_ids() -> None:
    data = SIX.assign(MRN=[*SIX["MRN"][:-1], 999])
    assert [*rows(ts.describe(data), "MRN")] == HIDDEN


@pytest.mark.parametrize("name", ["age", "children", "platelets", "weight"])
def test_a_number_that_differs_in_every_row_is_no_id(name: str) -> None:
    for data in (SIX, MANY):
        found = rows(ts.describe(data), name)
        assert "mean (SD)" in found and "min, median, max" in found
    assert rows(ts.describe(SIX), "age")["min, median, max"] == ["29, 51.5, 71"]


def test_long_numbers_with_another_number_of_digits_are_measured() -> None:
    """Income and steps are no ids. Those of one length are, such as MRN."""
    data = pd.DataFrame({"income": [52341 + 7003 * i for i in range(12)]})
    assert "mean (SD)" in rows(ts.describe(data), "income")


def test_a_flag_that_stands_once_prints_its_value() -> None:
    data = pd.DataFrame({"DTHFL": ["Y", *[None] * 11], "age": [*range(50, 62)]})
    assert rows(ts.describe(data), "DTHFL")["Y"] == ["1 (100.0%)"]


def test_ages_without_a_gap_are_no_row_numbers() -> None:
    data = pd.DataFrame({"age": [*range(41, 61)], "row": [*range(1, 21)],
                         "subject number": [*range(101, 121)]})  # fmt: skip
    found = ts.describe(data)
    assert rows(found, "age")["min, median, max"] == ["41, 50.5, 60"]
    assert [*rows(found, "row")] == [*rows(found, "subject number")] == HIDDEN
    assert "mean (SD)" in str(ts.describe(data[["age"]]))  # the screen


def test_names_that_only_end_like_an_id() -> None:
    data = pd.DataFrame({"covid": ["Yes", "No"] * 12, "steroid": [0, 1] * 12,
                         "uric_acid": [200 + 7 * i for i in range(24)],
                         "patient_weight": [*range(50, 98, 2)]})  # fmt: skip
    found = ts.describe(data)
    assert rows(found, "covid")["Yes"] == rows(found, "steroid")["1"] == ["12 (50.0%)"]
    assert "mean (SD)" in rows(found, "uric_acid")
    assert "mean (SD)" in rows(found, "patient_weight")


def test_words_that_only_look_like_the_name_of_an_id() -> None:
    names = ["pt", "case", "record", "random", "drug_name", "STUDYID", "PTCD"]
    data = pd.DataFrame({name: ["a", "b"] * 6 for name in names})
    found = ts.describe(data)
    for name in names:
        assert rows(found, name)["a"] == ["6 (50.0%)"]


def test_a_sentence_that_stands_once_does_not_print() -> None:
    """A column of comments is mostly empty, and the other values are short."""
    told_by = ["fell at home, wife Anna called", "moved to Leeds with daughter"]
    data = pd.DataFrame({"comment": [None] * 20 + ["ok", "ok", "Lost card", *told_by]})
    found = rows(ts.describe(data), "comment")
    assert found["ok"] == ["2 (40.0%)"] and found["Lost card"] == ["1 (20.0%)"]
    assert found["other text, each once"] == ["2 (40.0%)"]
    assert not any("Anna" in text or "Leeds" in text for text in found)
    by = ts.describe(data.assign(arm=["A", "B"] * 12 + ["A"]), by="arm")
    assert rows(by, "comment")["other text, each once"] == ["1 (33.3%)", "1 (50.0%)"]


def test_numbers_that_look_like_an_id_say_so_and_print_by_their_name() -> None:
    data = pd.DataFrame({"income": [20001 + 1717 * i for i in range(30)]})
    found = ts.describe(data)
    assert [*rows(found, "income")] == HIDDEN
    note = str(tr.Report(found))
    assert "income: numbers of 5 digits can be an id" in " ".join(note.split())
    assert 'ts.describe(data, "income")' in " ".join(note.split())
    assert "mean (SD)" not in rows(found, "income")
    assert "mean" in " ".join(rows(ts.describe(data, "income"), "income"))
    assert [*rows(ts.describe(SIX, "donorid"), "donorid")] == HIDDEN


def test_a_site_is_a_class() -> None:
    data = pd.DataFrame({"SITEID": ["101", "102", "103"] * 8, "age": [*range(24)]})
    for own in (data, data.astype({"SITEID": int})):
        assert rows(ts.describe(own), "SITEID")["101"] == ["8 (33.3%)"]
        assert rows(ts.describe(own, by="SITEID"), "age")["n"] == ["8", "8", "8"]


def test_rare_values_groups_and_ends_print_as_on_the_screen() -> None:
    """A mistyped "f" is what the file is for."""
    data = pd.DataFrame({"sex": [*"FFFFFFMMMMMM", "f"], "arm": ["A"] * 12 + ["B"],
                         "weight": [60, 61, 62, 60, 61, 62, 63, 64, 65, 63, 64, 65, 412]
                         })  # fmt: skip
    found = ts.describe(data)
    assert rows(found, "sex")["f"] == ["1 (7.7%)"]
    assert rows(found, "weight")["min, median, max"] == ["60, 63, 412"]
    by = ts.describe(data, by="arm")
    assert rows(by, "sex")["f"] == ["0", "1 (100.0%)"]
    assert rows(by, "weight")["min, median, max"] == ["60, 62.5, 65", "412, 412, 412"]


def test_more_than_ten_texts_are_free_text() -> None:
    data = pd.DataFrame({"term": [f"Term {i}" for i in range(11)] * 2})
    assert rows(ts.describe(data), "term")["distinct values"] == ["11"]
    assert "Term 1" not in str(tr.Report(ts.describe(data, "term")))


def test_a_mixed_column_and_wrong_dates_show_no_text() -> None:
    days = ["2024-01-01"] * 6 + ["2024-02-30", "told by his wife"]
    data = pd.DataFrame({"mix": [1, "his wife", 2.5, None] * 2, "day": days})
    text = str(tr.Report(ts.describe(data)))
    assert "his wife" not in text and "2024-02-30" not in text
    assert rows(ts.describe(data), "day")["not valid"] == ["2"]
    assert rows(ts.describe(data), "mix")["text"] == ["2 (33.3%)"]


def test_a_mixed_column_by_group() -> None:
    """Each group showed the counts of all rows."""
    data = pd.DataFrame({"mix": [1, "1", 2, "b", "c"], "arm": [*"AAABB"]})
    found = ts.describe(data, "mix", by="arm")
    assert rows(found, "mix") == {
        "n": ["3", "2"], "missing": ["0", "0"],
        "number": ["2 (66.7%)", "-"], "text": ["1 (33.3%)", "2 (100.0%)"],
    }  # fmt: skip


def test_groups_stand_beside_each_other() -> None:
    out = ts.describe(DATA, "age", "grade", "start", by="sex")
    assert [*rows(out, "grade")["n"]] == ["15", "9"]
    assert rows(out, "grade")["3"] == ["3 (20.0%)", "3 (33.3%)"]
    assert rows(out, "age")["median"] == ["37", "48.5"]
    head = str(tr.Report(out))
    assert "F" in head and "M" in head


def test_a_group_without_a_value() -> None:
    data = pd.DataFrame({"arm": ["A"] * 3 + ["B"] * 3, "x": [1.5, 2.5, 4, *[None] * 3],
                         "y": ["a", "a", "b", "b", "b", "b"]})  # fmt: skip
    out = ts.describe(data, by="arm")
    assert rows(out, "x")["mean (SD)"] == ["2.67 (1.26)", "-"]
    assert rows(out, "y")["a"] == ["2 (66.7%)", "0"]


def test_one_column_by_its_name_has_all_statistics() -> None:
    found = rows(ts.describe(DATA, "age"), "age")
    assert found["5%"] == ["31"] and found["sum"] == ["943"]
    assert "lowest" not in " ".join(found)


def test_what_looks_wrong_stands_in_it() -> None:
    data = pd.DataFrame({"country": ["Spain"] * 4 + ["spain"], "x": [1, 3, 4, 99, 99]})
    out = ts.describe(data)
    text = " ".join(str(tr.Report(out)).split())
    assert "Look at country: one word in several ways: Spain (4), spain (1)." in text
    assert "Look at x: 2 rows have 99, all others are 1 to 4." in text


def test_hidden_columns_have_no_hint() -> None:
    """A hint names values, and those of an id or of free text stay out."""
    text = [f"Called at home {i}" for i in range(12)]
    data = pd.DataFrame({"note": [*text, text[0].upper()], "arm": ["A"] * 13})
    assert "CALLED" in str(ts.describe(data))
    assert "Look at" not in str(tr.Report(ts.describe(data)))


def test_it_takes_steps_as_a_report() -> None:
    report = tr.Report(ts.describe(DATA)).title("Overview")
    assert "Overview" in str(report)


def test_labels_print_on_the_screen_too() -> None:
    assert "Age (years)" in str(ts.describe(DATA, labels=LABELS))


def test_polars_and_no_rows() -> None:
    frame = pl.from_pandas(DATA)
    assert isinstance(ts.describe(frame).__tabreport__()["data"], pl.DataFrame)
    assert "0 rows" in str(tr.Report(ts.describe(DATA.head(0))))


@pytest.mark.parametrize("by", ["USUBJID", "comment", "start"])
def test_groups_of_an_id_stop(tmp_path: Path, by: str) -> None:
    with pytest.raises(ts.InputError, match="by=") as found:
        ts.describe(DATA, "age", by=by).save(tmp_path / "a.xlsx")
    assert by in str(found.value)
    assert str(ts.describe(DATA, "age", by=by))  # the screen still shows it


def test_likely_mistakes_stop(tmp_path: Path) -> None:
    with pytest.raises(ts.InputError, match="labels="):
        ts.describe(DATA, labels=["Sex"])
    with pytest.raises((ts.InputError, tr.ReportError), match="xls"):
        ts.describe(DATA).save(tmp_path / "overview.xls")
    with pytest.raises((ts.InputError, tr.ReportError, TypeError)):
        ts.describe(DATA).save()


@pytest.mark.parametrize("by", [None, "arm"])
def test_every_column_of_the_file_has_a_label(by: str | None) -> None:
    """The statistics and their results stood below two empty labels."""
    age = [50, 61, 72, 43, 54, 65, 76, 47]
    data = pd.DataFrame({"arm": ["A", "B"] * 4, "age": age})
    labels = ts.describe(data, by=by).__tabreport__()["labels"]
    assert all(labels.values()), labels
    assert labels["statistic"] == "Statistic or value"
    assert labels["value_1"] == ("Result" if by is None else "A")
