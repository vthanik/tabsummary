"""What a user may write into a cell."""

import pytest

from tabular_summary import InputError
from tabular_summary._words import (
    NAMES,
    is_statistic,
    kind_of,
    read,
    read_all,
    read_times,
    shown,
)


def names(text, before="mean"):
    return read(text, before).names


@pytest.mark.parametrize(
    ("text", "want", "label"),
    [
        ("n", ("n",), "n"),
        ("N", ("N",), "N"),
        ("mean (sd)", ("mean", "sd"), "Mean (SD)"),
        ("mean ± sd", ("mean", "sd"), "Mean ± SD"),
        ("Mean, SD", ("mean", "sd"), "Mean, SD"),
        ("min - max", ("min", "max"), "Min - Max"),
        ("median (q1, q3)", ("median", "q1", "q3"), "Median (Q1, Q3)"),
        ("p5, p95, p97.5", ("p5", "p95", "p97.5"), "P5, P95, P97.5"),
        ("n (%)", ("n", "percent"), "n (%)"),
        ("n/N (percent)", ("n", "N", "percent"), "n/N (%)"),
        ("n (%) [events]", ("n", "percent", "events"), "n (%) [events]"),
        ("n (missing)", ("n", "missing"), "n (missing)"),
        ("geometric mean", ("geometric mean",), "Geometric mean"),
        ("geometric_cv", ("geometric cv",), "Geometric CV %"),
        ("mean (ci)", ("mean", "mean ci"), "Mean (95% CI)"),
        ("mean (low to high)", ("mean", "mean ci low", "mean ci high"),
         "Mean (95% CI low to 95% CI high)"),
        ("median (ci)", ("median", "median ci"), "Median (95% CI)"),
        ("n of N", ("n", "N"), "n of N"),
        ("{mean:.1f} ({sd:.2f})", ("mean", "sd"), "Mean (SD)"),
        ("{geometric mean}", ("geometric mean",), "Geometric mean"),
        ("{n} ({percent:.1%})", ("n", "percent"), "n (%)"),
    ],
)  # fmt: skip
def test_cells_and_their_row_names(text, want, label):
    found = read(text)
    assert found.names == want
    assert found.label() == label


@pytest.mark.parametrize(
    ("text", "label", "want"),
    [
        ("Average (SD): mean (sd)", "Average (SD)", ("mean", "sd")),
        ("Mean (95% CI): mean (ci)", "Mean (95% CI)", ("mean", "mean ci")),
        ("Average: {mean:.1f}", "Average", ("mean",)),
    ],
)
def test_an_own_name_stands_before_a_colon(text, label, want):
    assert (read(text).label(), read(text).names) == (label, want)


def test_digits_belong_to_their_number():
    cell = read("{mean:.1f} ({sd:.2f})")
    assert [(s.name, s.precision) for s in cell.slots] == [
        ("mean", ".1f"),
        ("sd", ".2f"),
    ]


def test_the_level_of_an_interval_follows_the_table():
    assert read("mean (ci)").label(0.9) == "Mean (90% CI)"
    assert read("mean (ci)").label(0.975) == "Mean (97.5% CI)"
    assert shown("percent ci low", 0.99) == "99% CI low"


def test_ci_belongs_to_the_number_before_it():
    assert names("ci", "percent") == ("percent ci",)
    assert names("median (min, max), ci") == ("median", "min", "max", "median ci")
    rows = read_all(["n", "geometric mean", "ci"])
    assert rows[2].names == ("geometric mean ci",)
    assert rows[2].lone_interval


@pytest.mark.parametrize(
    ("text", "say"),
    [
        ("meen (sd)", "Did you mean 'mean'"),
        ("mean (std)", "'std'"),
        ("{mean.__class__}", "not a statistic"),
        ("{mean!r}", "not allowed"),
        ("{0}", "not a statistic"),
        ("{mean[0]}", "not allowed"),
        ("{mean:.1e}", "not a precision"),
        ("{mean:>10}", "not a precision"),
        ("{mean", "brace"),
        ("{{mean}}", "brace"),
        ("mean (95% CI)", "without a number"),
        ("()", "names no statistic"),
        ("", "write a cell as text"),
        (3, "write a cell as text"),
        ("Label:", "is not a statistic"),
    ],
)
def test_what_cannot_be_read_stops_with_help(text, say):
    with pytest.raises(InputError, match=say.replace("(", r"\(")):
        read(text)


def test_an_empty_list_stops():
    with pytest.raises(InputError, match="the list is empty"):
        read_all([])


def test_none_stays_none():
    assert read_all(None) is None


def test_an_own_function_gives_the_name_of_the_row():
    def trimmed_mean(x):
        return 1

    assert read(trimmed_mean).label() == "Trimmed mean"
    assert read(lambda x: 1).label() == "Own"


def test_every_word_can_be_written_and_has_a_kind():
    for word in NAMES.keys() - {"stars"}:  # they stand behind a number
        assert is_statistic(word)
        assert kind_of(word)
        assert names(word if word != "percent" else "%") == (word,)
        assert names(f"{{{word}}}") == (word,)
    assert kind_of("mean ci low") == kind_of("mean")
    assert not is_statistic("AVAL")
    assert is_statistic("p97.5")


def test_a_list_with_too_many_times_stops():
    with pytest.raises(InputError, match="larger step"):
        read_times("0 to 100000 by 1", 1)


@pytest.mark.parametrize(
    ("text", "slots", "label"),
    [
        ("mean ci", ("mean ci",), "Mean 95% CI"),
        ("geometric_mean_ci", ("geometric mean ci",), "Geometric mean 95% CI"),
        ("percent ci", ("percent ci",), "95% CI"),
        ("% ci", ("percent ci",), "95% CI"),
        ("mean ci low", ("mean ci low",), "Mean 95% CI low"),
        ("mean (mean ci low to mean ci high)", ("mean", "mean ci low", "mean ci high"),
         "Mean (95% CI low to 95% CI high)"),
        ("{percent ci low:.1f}", ("percent ci low",), "95% CI low"),
        ("Interval: {mean ci:.2f}", ("mean ci",), "Interval"),
    ],
)  # fmt: skip
def test_an_interval_can_be_called_by_its_full_name(text, slots, label):
    cell = read(text)
    assert cell.names == slots
    assert cell.label() == label


def test_a_lone_ci_is_the_interval_of_the_mean_not_of_the_sd_beside_it():
    assert read_all(["mean (sd)", "ci"])[1].names == ("mean ci",)
    assert names("mean (sd), ci") == ("mean", "sd", "mean ci")
    assert names("sd (ci)") == ("sd", "sd ci")
    assert read_all(["sd", "ci"])[1].names == ("sd ci",)


@pytest.mark.parametrize(
    ("cells", "below"),
    [
        (["mean", "ci"], [False, True]),
        (["geometric mean", "mean ci"], [False, False]),
        (["mean", "mean ci"], [False, True]),
        (["mean (ci)", "ci"], [False, False]),
        (["mean", "n", "ci"], [False, False, False]),
        (["ci", "n"], [False, False]),
        ("ci", [False]),
    ],
)
def test_an_interval_stands_under_its_own_statistic_only(cells, below):
    assert [c.below for c in read_all(cells)] == below


def test_an_interval_away_from_its_statistic_says_what_it_is_of():
    away = read_all(["median", "n", "ci"])[2]
    assert away.label(0.9) == "Median 90% CI"
    assert read_all(["median", "ci"])[1].label() == "95% CI"


@pytest.mark.parametrize("text", ["mean}", "mean (sd)}", "mean {", "}mean{"])
def test_a_brace_too_many_stops(text):
    with pytest.raises(InputError, match="brace"):
        read(text)


def test_a_colon_inside_a_name_does_not_end_it():
    cell = read("Ratio 1:2: median")
    assert (cell.label(), cell.names) == ("Ratio 1:2", ("median",))
    assert read("Average:mean").label() == "Average"


def test_the_interval_of_a_percent_that_is_not_shown_says_so():
    assert read("n (ci)", "percent").label() == "n (95% CI of %)"
    assert read("n (% ci)").label() == "n (95% CI of %)"
    assert read("n (%) [ci]").label() == "n (%) [95% CI]"
    assert read("N (percent ci low to percent ci high)").label(0.9) == (
        "N (90% CI of % low to 90% CI of % high)"
    )


def test_the_name_that_a_row_prints_can_be_written() -> None:
    assert read("median follow-up (ci)").names == ("follow-up", "follow-up ci")
    assert read("{median follow-up:.1f}").names == ("follow-up",)
