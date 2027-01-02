"""How a number becomes text: rounding as SAS does it, and nothing that misleads."""

import math
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

import pytest

from tabsummary._print import (
    Places,
    figures,
    fixed,
    is_precision,
    number,
    p_value,
    percent,
    places,
    rounded,
)


def test_every_percent_up_to_500_rounds_half_up():
    """125,750 pairs, against whole numbers alone."""
    wrong = []
    for denominator in range(1, 501):
        for count in range(1, denominator):
            # tenths of a percent, half up, without any decimal fraction
            tenths = (2 * 1000 * count + denominator) // (2 * denominator)
            want = f"{tenths // 10}.{tenths % 10}"
            want = {"0.0": "<0.1", "100.0": ">99.9"}.get(want, want)
            if percent(count, denominator, ".1f") != want:
                wrong.append((count, denominator))
    assert not wrong


@pytest.mark.parametrize(
    ("count", "denominator", "precision", "text"),
    [
        (1, 16, ".1f", "6.3"),  # Python itself prints 6.2
        (6, 96, ".1f", "6.3"),
        (53, 86, ".1f", "61.6"),
        (53, 86, ".1%", "61.6%"),
        (53, 86, ".0%", "62%"),
        (0, 34, ".1f", "0"),
        (0, 34, ".0%", "0%"),
        (34, 34, ".1f", "100"),
        (34, 34, ".1%", "100%"),
        (1, 2500, ".1f", "<0.1"),
        (2499, 2500, ".1f", ">99.9"),
        (1, 2500, ".0%", "<1%"),
        (2499, 2500, ".0%", ">99%"),
        (1, 8, ".2f", "12.50"),
        (53, 86, ".3g", "61.6"),
        (1, 3000, ".2g", "0.033"),
        (2999, 3000, ".3g", ">99.9"),
        (2999, 3000, ".2g", ">99"),
        (3000, 3000, ".3g", "100"),
    ],
)
def test_a_percent_never_says_nobody_or_everybody_by_rounding(
    count, denominator, precision, text
):
    assert percent(count, denominator, precision) == text


@pytest.mark.parametrize(
    ("value", "decimals", "text"),
    [
        (0.285, 2, "0.29"),  # binary 0.28499999
        (1.005, 2, "1.01"),
        (2.5, 0, "3"),
        (-2.5, 0, "-3"),
        (-0.04, 1, "0.0"),
        (-0.0, 1, "0.0"),
        (0, 0, "0"),
        (75.20930232558139, 1, "75.2"),
        (1234.5, 0, "1235"),
        (1e300, 0, "1" + "0" * 300),
        (0.1 + 0.2, 12, "0.300000000000"),
        (123456789.123, 3, "123456789.123"),
        (4503599627370497.0, 0, "4503599627370497"),
    ],
)
def test_half_goes_away_from_zero(value, decimals, text):
    assert rounded(value, decimals) == text


def test_rounding_agrees_with_exact_fractions():
    """All thousandths from -5 to 5, rounded to two and one decimals."""
    for k in range(-5000, 5001):
        for decimals in (1, 2):
            size = 10**decimals
            up = math.floor(Fraction(abs(k), 1000) * size + Fraction(1, 2))
            want = f"{Decimal(up) / size:.{decimals}f}"
            want = want if k >= 0 or up == 0 else f"-{want}"
            assert rounded(k / 1000, decimals) == want


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (1234.56, "1230"),
        (2.5, "2.50"),
        (0.9996, "1.00"),
        (-9.996, "-10.0"),
        (1.005, "1.01"),
        (0.00098765, "0.000988"),
        (0.0000004, "0.000000400"),
        (99.96, "100"),
        (999.6, "1000"),
        (0, "0"),
        (123, "123"),
        (1230000.0, "1230000"),
    ],
)
def test_three_significant_figures_have_no_exponent(value, text):
    """The table of the plan, section 3."""
    assert figures(value, 3) == text


def test_significant_figures_for_all_sizes():
    for size in range(-12, 13):
        for lead in (1.0, 1.2345, 5.555, 9.994, 9.996):
            value = lead * 10.0**size
            text = figures(value, 3)
            want = Decimal(f"{value:.12g}")
            unit = Decimal(1).scaleb(want.adjusted() - 2)
            assert Decimal(text) == want.quantize(unit, ROUND_HALF_UP)
            assert "e" not in text.lower()
            shown = text.replace(".", "").strip("0")
            assert len(shown) <= 3


@pytest.mark.parametrize(
    ("value", "precision", "text"),
    [
        (0.0004, ".3f", "<0.001"),
        (0.001, ".3f", "0.001"),
        (0.0295, ".3f", "0.030"),
        (0.9999, ".3f", ">0.999"),
        (1, ".3f", ">0.999"),
        (0.004, ".2f", "<0.01"),
        (0.03, ".2f", "0.03"),
        (0.00002, ".3g", "<0.0001"),
        (0.02345, ".3g", "0.0235"),
        (0.0004, "x.xxxx", "0.0004"),
    ],
)
def test_a_p_value_is_never_0_and_never_1(value, precision, text):
    assert p_value(value, precision) == text


# ---- decimals from the data


@pytest.mark.parametrize(
    ("values", "data", "mean", "sd", "least"),
    [
        ([75, 61, 70], 0, 1, 2, 0),  # age: 75.2 (8.59), 52
        ([4.1, 3.9, 4.4], 1, 2, 3, 1),  # potassium: 4.18 (0.372)
        ([54.4, 80.3, 62.6], 1, 1, 2, 1),  # weight: not 62.76
        ([2.2844, 2.34566, 2.1], 5, 2, 3, 2),  # calcium in other units
        ([1200, 3400], 0, 1, 2, 0),  # never less than one
        ([0.004, 0.005], 3, 4, 5, 3),
        ([], 0, 1, 2, 0),
        ([math.nan, math.inf], 0, 1, 2, 0),
        ([0.0, 0.0], 0, 1, 2, 0),
        ([0, 0, 0, 0.123], 3, 3, 4, 3),  # the middle of those that are not zero
        ([10.0] * 99 + [10.123], 0, 1, 2, 3),  # one odd value: only the maximum
        ([70.0] * 19 + [82.0] * 19 + [59.5, 91.5], 0, 1, 2, 1),  # 59.5, not 60
        ([2.295, 2.105, 2.445], 3, 2, 3, 3),  # 2.105 stands in the data, 2.11 does not
        ([70.1] * 99 + [70.30000001], 1, 1, 2, 1),
    ],
)
def test_decimals_follow_the_data(values, data, mean, sd, least):
    found = places(values)
    assert (found.data, found.centre, found.spread, found.same) == (
        data, mean, sd, least,
    )  # fmt: skip


def test_said_decimals_have_no_limit():
    found = places([80.0, 70.5], said=2)
    assert (found.data, found.centre, found.spread, found.same) == (2, 3, 4, 2)


# ---- the ways to write it


@pytest.mark.parametrize(
    "text",
    [".1f", ".12f", ".0%", ".1%", ".3g", "data", "data+1", "data + 2", "xx.x", "XX.XX",
     "xx", "xx.x%"],
)  # fmt: skip
def test_known_precisions(text):
    assert is_precision(text)


@pytest.mark.parametrize(
    "text",
    ["", "1f", "%.1f", ".1e", ".0g", "data-1", "x.y", "{:.1f}", ".123f", 1, None],
)
def test_other_texts_are_no_precision(text):
    assert not is_precision(text)


@pytest.mark.parametrize(
    ("precision", "want"),
    [("xx.x", (1, "")), ("xx.xx%", (2, "%")), ("xxx", (0, "")), ("data", (1, "")),
     ("data+2", (3, "")), (".0%", (0, "%"))],
)  # fmt: skip
def test_decimals_and_sign(precision, want):
    assert fixed(precision, Places(1, 2, 1)) == want


def test_a_wrong_precision_does_not_get_through():
    with pytest.raises(ValueError, match="bad"):
        fixed("bad", Places(0, 1, 0))


def test_number_takes_all_kinds():
    own = Places(1, 2, 1)
    assert number(4.176, "data+1", own) == "4.18"
    assert number(4.176, ".3g", own) == "4.18"
    assert number(41.76, ".1%", own) == "41.8%"
