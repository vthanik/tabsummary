"""``pages=``: the same figure for each value of a column, each on its own page."""

import contextlib
import re

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

ARMS = ["Placebo", "Low", "High"]
PEOPLE = pd.DataFrame(
    {
        "id": range(60), "arm": [ARMS[i % 3] for i in range(60)],
        "sex": ["F" if i % 4 else "M" for i in range(60)],
        "region": ["Asia"] * 40 + ["Europe"] * 20,
        "age": [40 + 7 * i % 41 for i in range(60)],
        "days": [5 + 11 * i % 97 for i in range(60)],
        "died": [i % 2 for i in range(60)],
    }
)  # fmt: skip
"""F has 45 subjects and M has 15."""
EVENTS = pd.DataFrame(
    [(i, t, "Serious" if (i + k) % 5 else "Mild")
     for i in range(60) for k, t in enumerate(["Rash", "Cough", "Pain"])
     if (i + k) % 3],
    columns=["id", "term", "grade"],
)  # fmt: skip
VISITS = pd.DataFrame(
    [(i, p, w, 10 * j + i % 7 + w) for i in range(60)
     for j, p in enumerate(["ALT", "AST"]) for w in (0, 4, 8)],
    columns=["id", "param", "week", "value"],
)  # fmt: skip
NAMED_VISITS = VISITS[VISITS["param"] == "ALT"].assign(
    id=lambda d: [f"C-{i:03}" for i in d["id"]]
)
SAID = {"id": "id", "by": "arm", "levels": {"arm": ARMS}}
NAMES = {"sex": "Sex", "arm": "Treatment"}


def box(**more):
    return ts.plot.boxplot(PEOPLE, "age", **{**SAID, "labels": NAMES, **more})


def study(**more):
    return ts.subject_data(PEOPLE, **{**SAID, "labels": NAMES, **more})


def headings(plot):
    return [" ".join(texts(p._layout_of(), "panel_labels")) for p in plot._pages()]


def sizes(plot):
    """The N of each page."""
    return [int(p.numbers["n"].sum()) for p in plot._pages()]


# ---- which pages, and their label


def test_one_page_for_each_value():
    plot = box(pages="sex")
    assert headings(plot) == ["Sex: F", "Sex: M"]
    assert sizes(plot) == [45, 15]
    assert not any(faults(p._layout_of()) for p in plot._pages())
    assert plot.alt.startswith("Sex: F. ")


def test_the_first_column_changes_slowest():
    plot = study().plot.boxplot("age", pages=["arm", "sex"])
    assert headings(plot) == [
        f"Treatment: {arm}, Sex: {sex}" for arm in ARMS for sex in ("F", "M")
    ]
    count = PEOPLE.groupby(["arm", "sex"]).size()
    assert sizes(plot) == [count[arm, sex] for arm in ARMS for sex in ("F", "M")]
    turned = study().plot.boxplot("age", pages=["sex", "arm"])
    assert headings(turned)[:2] == [f"Sex: F, Treatment: {a}" for a in ARMS[:2]]


def test_levels_give_the_order_the_names_and_joined_values():
    levels = {"arm": ARMS, "sex": {"Men": "M", "Women": "F"}}
    assert headings(box(pages="sex", levels=levels)) == ["Sex: Men", "Sex: Women"]
    both = {"sex": {"Everybody": ["F", "M"], "Women": "F"}}
    assert sizes(box(pages="sex", by=None, levels=both)) == [60, 45]


@pytest.mark.parametrize("kind", ["raw", "subject_data", "study"])
def test_n_is_that_of_the_page(kind):
    if kind == "raw":
        plot = ts.plot.bars(PEOPLE, "died", pages="sex", **SAID)
    elif kind == "subject_data":
        plot = ts.plot.bars(EVENTS, "term", subject_data=PEOPLE, pages="sex", **SAID)
    else:
        plot = study().plot.bars(EVENTS, "term", pages="sex")
    count = PEOPLE.groupby(["sex", "arm"]).size()
    for page, sex in zip(plot._pages(), ("F", "M"), strict=True):
        seen = page.numbers.drop_duplicates("group").set_index("group")["N"]
        assert seen.to_dict() == count[sex].to_dict()


def test_a_page_has_the_numbers_of_its_subjects_alone():
    plot = study().plot.bars(EVENTS, "term", pages="sex")
    women = PEOPLE[PEOPLE["sex"] == "F"]
    alone = ts.subject_data(women, **SAID).plot.bars(
        EVENTS[EVENTS["id"].isin(women["id"])], "term"
    )
    here = plot._pages()[0].numbers.drop(columns="sex")
    pd.testing.assert_frame_equal(here.reset_index(drop=True), alone.numbers)


def test_a_column_of_the_records_keeps_n():
    plot = study().plot.means(VISITS, "value", x="week", pages="param")
    assert headings(plot) == ["param: ALT", "param: AST"]
    first, second = (p.numbers for p in plot._pages())
    assert first["value"].max() < second["value"].max() and first["n"].max() == 20
    events = study().plot.bars(EVENTS, "term", pages="grade")
    assert {v for p in events._pages() for v in p.numbers["N"]} == {20}
    mixed = study().plot.means(VISITS, "value", x="week", pages=["param", "sex"])
    assert headings(mixed)[1] == "param: ALT, Sex: M"
    assert [p.numbers["n"].max() for p in mixed._pages()] == [15, 5, 15, 5]


def test_where_acts_before_the_pages():
    assert sizes(box(pages="sex", where={"age": ">=60"})) == [
        ((PEOPLE["sex"] == s) & (PEOPLE["age"] >= 60)).sum() for s in ("F", "M")
    ]
    assert headings(box(pages="sex", where={"sex": "M"})) == ["Sex: M"]


def test_polars_gives_the_same_pages():
    plot = ts.plot.boxplot(pl.from_pandas(PEOPLE), "age", pages="sex", **SAID)
    assert isinstance(plot.numbers, pl.DataFrame)
    assert plot.numbers["value" if "value" in plot.numbers else "mean"].to_list() == (
        pytest.approx(box(pages="sex").numbers["mean"].tolist())
    )


# ---- combinations without subjects, and empty values


SOME = PEOPLE[~((PEOPLE["arm"] == "Low") & (PEOPLE["sex"] == "M"))]


def test_a_combination_without_subjects_has_no_page():
    plot = ts.plot.histogram(SOME, "age", id="id", pages=["arm", "sex"])
    assert "arm: Low, sex: M" not in headings(plot) and len(headings(plot)) == 5


def test_a_combination_that_levels_list_has_a_page():
    levels = {"arm": ARMS, "sex": ["M", "F"]}
    plot = ts.plot.histogram(SOME, "age", id="id", pages=["arm", "sex"], levels=levels)
    assert len(headings(plot)) == 6
    empty = plot._pages()[2]
    assert headings(plot)[2] == "arm: Low, sex: M"
    assert "No values" in texts(empty._layout_of())
    plot.bars(color="gray").title("Age")._bytes("png", 50)
    nobody = ts.plot.histogram(
        SOME, "age", pages="sex", levels={"sex": ["X", "F", "M"]}
    )
    assert "No values" in texts(nobody._pages()[0]._layout_of())
    nobody.bars(color="gray").x_axis(label="Years")._bytes("png", 50)


def test_subjects_without_events_have_a_page_too():
    few = EVENTS[EVENTS["id"].isin(PEOPLE[PEOPLE["sex"] == "F"]["id"])]
    plot = study().plot.bars(few, "term", pages="sex")
    assert headings(plot)[1] == "Sex: M"
    assert len(plot._pages()[1].numbers) == 0
    assert "No values" in texts(plot._pages()[1]._layout_of())


def test_empty_values_are_the_last_page():
    people = PEOPLE.assign(sex=PEOPLE["sex"].where(PEOPLE["id"] != 5))
    plot = ts.plot.histogram(people, "age", id="id", pages="sex")
    assert headings(plot) == ["sex: F", "sex: M", "sex: Missing"]
    lost = PEOPLE.assign(arm=PEOPLE["arm"].where(PEOPLE["id"] != 5))
    subjects = ts.subject_data(lost, id="id", by="arm")
    with pytest.raises(InputError, match=r'arm is empty for 1 subject.*"arm": "!="'):
        subjects.plot.histogram("age", pages="arm")


# ---- the groups


def test_a_group_keeps_its_color_on_every_page():
    some = SOME.assign(
        arm=SOME["arm"].replace({"Placebo": "A", "Low": "B", "High": "C"})
    )
    plot = ts.plot.boxplot(some, "age", id="id", by="arm", pages="sex")
    whole = ts.plot.boxplot(some, "age", id="id", by="arm")

    def colors(one):
        looks = one._looks()
        return {m.group: looks.look("boxes", m.group, own=m.own)["color"]
                for p in one._layout_of().plots for m in p.marks
                if m.part == "boxes"}  # fmt: skip

    want = colors(whole)
    for page in plot._pages():
        assert colors(page).items() <= want.items()
    assert set(colors(plot._pages()[1])) == {"A", "C"}


def test_the_treatment_on_the_pages_and_as_groups_stops():
    with pytest.raises(InputError, match="arm is also in by="):
        box(pages="arm")
    with pytest.raises(InputError, match="sex is also in panels="):
        box(pages="sex", panels="sex")
    plot = study().plot.boxplot("age", pages="arm")
    assert sizes(plot) == [20, 20, 20]
    with pytest.raises(
        InputError, match=r"arm is on the pages.*Leave it out of pages="
    ):
        plot.add_comparison("p-value", reference="Placebo")


def test_total_gives_last_pages_if_the_treatment_is_on_the_pages():
    total = {"total": "All subjects"}
    plot = study().plot.boxplot("age", pages=["arm", "sex"], **total)
    assert headings(plot)[-2:] == [
        "Treatment: All subjects, Sex: F", "Treatment: All subjects, Sex: M"
    ]  # fmt: skip
    assert sizes(plot)[-2:] == [45, 15]
    assert plot._pages()[-1]._spec.groups == ("All subjects",)
    beside = study().plot.boxplot("age", pages="sex", **total)
    assert beside._pages()[0]._spec.groups == (*ARMS, "All subjects")
    own = ts.plot.histogram(PEOPLE, "age", id="id", pages="arm", total=True)
    assert headings(own)[-1] == "arm: Total" and len(own._pages()) == 4


def test_a_comparison_is_made_on_each_page():
    plot = box(pages="sex").title("Age").add_comparison("p-value", reference="Placebo")
    rows = plot.results.query("statistic == 'p-value'").set_index(["sex", "group"])
    for sex in ("F", "M"):
        alone = box(where={"sex": sex}).add_comparison("p-value", reference="Placebo")
        want = alone.results.query("statistic == 'p-value'").set_index("group")
        for arm in ARMS[1:]:
            assert rows["value"][sex, arm] == want["value"][arm]
    assert headings(plot) == ["Sex: F", "Sex: M"]
    assert "Age" in texts(plot._pages()[1]._layout_of(), "title")


# ---- the words in the title and in the name of the file


def test_the_value_in_the_title_is_not_said_again():
    plot = study().plot.boxplot("age", pages=["arm", "sex"]).title("Age, {sex}", "x")
    page = plot._pages()[1]
    assert texts(page._layout_of(), "title") == ["Age, M", "x"]
    assert headings(plot)[1] == "Treatment: Placebo"
    both = plot.title("{arm}: {sex}")
    assert headings(both)[0] == ""
    with pytest.raises(InputError, match=r"title\(\): \{sx\} is not known.*sex"):
        plot.title("{sx}")._layout_of()
    literal = box().title("Set {1, 2}")
    assert texts(literal._layout_of(), "title") == ["Set {1, 2}"]


def files(folder):
    return sorted(path.name for path in folder.iterdir())


def test_each_page_has_its_own_file(tmp_path):
    plot = box(pages="sex")
    plot.save(tmp_path / "age-{sex}.png", tmp_path / "age-{sex}.pdf", dpi=40)
    assert files(tmp_path) == ["age-F.pdf", "age-F.png", "age-M.pdf", "age-M.png"]
    with pytest.raises(InputError, match=r"2 pictures.*\{sex\}"):
        plot.save(tmp_path / "age.png")
    levels = {"sex": {"F/M": "F", "F:M": "M"}}
    with pytest.raises(InputError, match=r"same file name, .*F-M\.png"):
        box(pages="sex", by=None, levels=levels).save(tmp_path / "{sex}.png")
    assert not (tmp_path / "F-M.png").exists()


def test_one_pdf_holds_all_pages(tmp_path):
    plot = box(pages="sex").title("Age, {sex}").layout(width=6, height=4)
    path, other = tmp_path / "age.pdf", tmp_path / "again.pdf"
    assert plot.save(path) is plot and files(tmp_path) == ["age.pdf"]
    text = path.read_bytes()
    assert len(re.findall(rb"/Type /Page\b", text)) == 2
    assert text.count(b"/MediaBox [ 0 0 432 288 ]") == 2
    assert b"CreationDate" not in text and b"/Title (" in text
    plot.save(other, tmp_path / "{sex}.png", tmp_path / "{sex}.pdf", dpi=40)
    assert files(tmp_path) == [
        "F.pdf", "F.png", "M.pdf", "M.png", "again.pdf", "age.pdf",
    ]  # fmt: skip
    assert other.read_bytes() == text
    for kind in ("png", "svg", "tiff", "eps", "html"):
        with pytest.raises(InputError, match=rf'"all-\{{sex\}}\.{kind}".*"all\.pdf"'):
            plot.save(tmp_path / f"all.{kind}")
    # "{sex}" alone does not name each page of both columns.
    with pytest.raises(InputError, match="same file name"):
        box(pages=["sex", "region"]).save(tmp_path / "all-{sex}.pdf")


def test_one_pdf_shows_the_same_as_a_file_for_each_page(tmp_path):
    pdfium = pytest.importorskip("pypdfium2")
    plot = box(pages="sex").title("Age, {sex}")
    plot.save(tmp_path / "all.pdf", tmp_path / "{sex}.pdf")

    def seen(name, page):
        with contextlib.closing(pdfium.PdfDocument(tmp_path / name)) as file:
            return file[page].render(scale=1).to_numpy().tobytes()

    assert seen("all.pdf", 0) == seen("F.pdf", 0) != seen("M.pdf", 0)
    assert seen("all.pdf", 1) == seen("M.pdf", 0)


def test_pages_of_a_figure_that_has_several_pictures_itself(tmp_path):
    plot = study().plot.dots(EVENTS, "term", pages="sex", per_page=2)
    assert headings(plot) == ["Sex: F", "Sex: F", "Sex: M", "Sex: M"]
    plot.save(tmp_path / "{sex}-{page}.png", dpi=40)
    assert files(tmp_path) == ["F-1.png", "F-2.png", "M-1.png", "M-2.png"]


def test_a_report_has_a_page_for_each():
    tr = pytest.importorskip("tabreport")
    plot = box(pages="sex").title("Age, {sex}")
    parts = plot.__tabreport__()["data"]
    assert len(parts) == 2 and parts[1].__tabreport__()["title"] == ["Age, M"]
    assert tr.Report(plot) is not None


def test_numbers_and_results_name_the_page():
    plot = box(pages="sex")
    assert next(iter(plot.numbers.columns)) == "sex"
    assert set(plot.results["sex"]) == {"F", "M"}
    named = PEOPLE.rename(columns={"sex": "group"})
    clash = ts.plot.boxplot(named, "age", id="id", by="arm", pages="group").numbers
    assert set(clash["page_group"]) == {"F", "M"} and set(clash["group"]) == {*ARMS}


# ---- every figure


def test_a_figure_without_axes_has_pages_too():
    more = {"id": "id", "pages": "region", "subject_data": PEOPLE}
    plot = ts.plot.sunburst(PEOPLE, ["arm", "sex"], id="id", pages="region")
    assert [t[0] for t in map(str.split, headings(plot))] == ["region:"] * 2
    venn = ts.plot.upset(EVENTS, "term", **more)
    assert len(venn._pages()) == 2


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"pages": "sx"}, "pages=: there is no variable 'sx'.*'sex'"),
        ({"pages": ["sex", "sex"]}, "sex is listed twice"),
        ({"pages": 3}, "write a variable, or a list of variables"),
        ({"pages": []}, "write a variable, or a list of variables"),
    ],
)
def test_a_wrong_word_is_an_error(more, says):
    with pytest.raises(InputError, match=says):
        box(**more)


def test_a_table_has_its_numbers_already():
    table = (
        ts.table(PEOPLE, id="id", columns="arm").add_count("sex")
        .add_comparison("risk ratio (ci)", reference=ARMS[0])
    )  # fmt: skip
    with pytest.raises(InputError, match="calculated already"):
        ts.plot.forest(table, pages="sex")


def test_warnings_come_once_and_values_on_no_page_are_told():
    with pytest.warns(ts.SummaryWarning, match="15 rows with a value of sex") as seen:
        box(pages="sex", levels={"arm": ARMS, "sex": ["F"]})
    assert len(seen) == 1


def test_the_pages_of_random_data_hold_every_subject_once():
    g = np.random.default_rng(4)
    for _ in range(5):
        n = int(g.integers(20, 90))
        data = pd.DataFrame({"a": g.choice(["x", "y", "z"], n),
                             "b": g.choice(["1", "2"], n), "v": g.normal(size=n)}
                            )  # fmt: skip
        plot = ts.plot.boxplot(data, "v", pages=["a", "b"])
        assert sum(sizes(plot)) == n


@pytest.mark.parametrize(
    "draw",
    [
        lambda s: s.plot.waterfall("age", pages="sex"),
        lambda s: s.plot.swimmer("days", pages="sex"),
        lambda s: s.plot.lines(NAMED_VISITS, "value", x="week", pages="sex"),
        lambda s: s.plot.spider(NAMED_VISITS, "value", x="week", pages="sex"),
    ],
    ids=["waterfall", "swimmer", "lines", "spider"],
)
def test_subjects_with_a_text_as_id_have_their_place_on_a_page(draw):
    named = PEOPLE.assign(id=[f"C-{i:03}" for i in PEOPLE["id"]])
    plot = draw(ts.subject_data(named, **SAID))
    assert {p._spec.page["sex"][1] for p in plot._pages()} == {"F", "M"}


def test_a_group_that_a_page_lacks_leaves_the_other_groups_their_colors():
    lacking = PEOPLE[(PEOPLE["sex"] == "F") | (PEOPLE["arm"] != "High")]
    plot = ts.plot.boxplot(lacking, "age", id="id", by="arm", pages="sex")
    women, men = plot._pages()
    assert men._spec.groups == women._spec.groups
    assert len(women._spec.groups) == 3


def test_the_message_names_the_file_that_all_pictures_share(tmp_path):
    with pytest.raises(InputError) as said:
        box(pages="sex").save(tmp_path / "age-{sex}.png", tmp_path / "all.svg")
    assert 'save("all-{sex}.svg")' in str(said.value)
    assert [*tmp_path.iterdir()] == []


# ---- which pages: a combination, the levels, where= and the records


def test_a_combination_that_one_column_names_needs_subjects():
    some = PEOPLE[(PEOPLE["sex"] == "F") | (PEOPLE["region"] == "Asia")]
    said = {"id": "id", "pages": ["sex", "region"]}
    seen = {"F": "F", "M": "M"}
    one = ts.plot.boxplot(some, "age", **said, levels={"sex": seen})
    assert headings(one) == [
        "sex: F, region: Asia", "sex: F, region: Europe", "sex: M, region: Asia",
    ]  # fmt: skip
    regions = {"Asia": "Asia", "Europe": "Europe"}
    both = ts.plot.boxplot(some, "age", **said, levels={"sex": seen, "region": regions})
    assert headings(both)[3:] == ["sex: M, region: Europe"]
    assert "No values" in both._pages()[3].alt


def test_the_levels_of_the_call_win_over_those_of_the_subjects():
    trial = ts.subject_data(PEOPLE, id="id", levels={"sex": ["F", "M"]})
    assert headings(trial.plot.boxplot("age", pages="sex")) == ["sex: F", "sex: M"]
    own = {"sex": {"Men": "M", "Women": "F"}}
    plot = trial.plot.boxplot("age", pages="sex", levels=own)
    assert headings(plot) == ["sex: Men", "sex: Women"] and sizes(plot) == [15, 45]


def test_where_chooses_the_subjects_whose_pages_there_are():
    plot = study().plot.boxplot("age", pages="sex", where={"sex": "M"})
    assert headings(plot) == ["Sex: M"] and sizes(plot) == [15]


def test_a_page_needs_records_of_its_own_subjects():
    women = {*PEOPLE.loc[PEOPLE["sex"] == "F", "id"]}
    serious = (EVENTS["grade"] == "Serious") & ~EVENTS["id"].isin(women)
    plot = study().plot.dots(EVENTS[~serious], "term", pages=["sex", "grade"])
    assert headings(plot) == [
        "Sex: F, grade: Mild", "Sex: F, grade: Serious", "Sex: M, grade: Mild",
    ]  # fmt: skip


def test_two_names_that_are_one_file_on_macos_and_windows(tmp_path):
    codes = PEOPLE.assign(sex=PEOPLE["sex"].replace({"M": "f"}))
    plot = ts.plot.boxplot(codes, "age", id="id", pages="sex")
    assert sorted(headings(plot)) == ["sex: F", "sex: f"]
    with pytest.raises(InputError, match="same file name"):
        plot.save(tmp_path / "{sex}.png")
    assert [*tmp_path.iterdir()] == []


@pytest.mark.parametrize("name", ["means", "boxplot", "lines"])
def test_panels_with_other_units_have_their_own_axis_on_each_page(name):
    """``pages=`` put a pressure and a count of cells on one axis, as a flat line."""
    rows = pd.DataFrame(
        {
            "id": [*range(40)] * 2,
            "sex": ["F", "M"] * 40,
            "test": ["Pressure"] * 40 + ["Cells"] * 40,
            "visit": 1,
            "value": [120 + i % 20 for i in range(40)]
            + [4000 + 50 * (i % 20) for i in range(40)],
        }
    )
    figure = getattr(ts.plot, name)
    words = {"id": "id", "x": "visit", "panels": "test"}
    plot = figure(rows, "value", pages="sex", **words)
    for one in plot._pages():
        cells, pressure = (p.y.scale for p in one._layout_of().plots)
        assert pressure.high < 1000 < cells.low
