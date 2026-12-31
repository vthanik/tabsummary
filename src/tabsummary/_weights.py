"""Surveys in a table: ``weights=``, ``strata=`` and ``clusters=``.

The numbers come from ``stat/survey.py``. The design holds every row of the data. What
``where=``, a group or a block takes is a subgroup of it, so that the errors are right.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

import numpy as np

from ._data import Data, Mask
from ._errors import InputError, nearest
from ._words import CUMULATIVE, PERCENTILE, Pattern, ci
from .stat._answer import Answer

if TYPE_CHECKING:
    from ._groups import Group
    from .stat.survey import SurveyDesign

Words = tuple[str | None, str | None, str | None]
"""The columns of ``weights=``, ``strata=`` and ``clusters=``."""
UNWEIGHTED = ("n unweighted", "N unweighted")
METHODS = {
    "mean ci": "t interval with the survey design",
    "median ci": "Woodruff interval with the survey design",
    "median": "weighted, interpolated",
    "q1": "weighted, interpolated",
    "q3": "weighted, interpolated",
    "percent ci": "Wald interval with the survey design",
}
_OF_MEAN = ("mean", "se", "mean ci", "cv")
_ENDS = ("min", "max", "range")
_NUMBERS = (
    "n", "N", "missing", "missing percent", *UNWEIGHTED, *_OF_MEAN, "sd", "variance",
    "median", "median ci", "q1", "q3", "iqr", *_ENDS, "sum",
)  # fmt: skip
_COMPARE = {"to", "measure", "groups", "place", "of", "confidence"}
_TEST = {
    "stars", "tests", "method", "correct_for", "family", "statistic", "mark_tests",
}  # fmt: skip


def survey(
    data: Data, words: Words | None, keep: Mask
) -> tuple[Weights | None, Mask, list[str]]:
    """The weights of the data, the rows that stay in the table, and notes."""
    words = words or (None, None, None)
    weights, strata, clusters = words
    if weights is None:
        for word, name in (("strata", strata), ("clusters", clusters)):
            if name is not None:
                raise InputError(
                    f"{word}= says how a survey was drawn, so it needs weights= too. "
                    "To compare inside strata write .compare(strata=...)."
                )
        return None, keep, []
    from .stat.survey import survey_design

    for word, name in zip(("weights", "strata", "clusters"), words, strict=True):
        if name is not None:
            data.need(name, f"{word}=")
    w = data.floats(weights, "weights=")
    design = survey_design(
        w,
        strata=None if strata is None else data.values(strata),
        clusters=None if clusters is None else data.values(clusters),
    )
    lost = int((keep & ~(design.weights > 0)).sum())
    keep = keep & (design.weights > 0)
    said = f"Excluded: {lost} row{'s' * (lost > 1)} with a missing or zero weight."
    return Weights(design, keep, data, words), keep, [said] if lost else []


@dataclass(frozen=True, eq=False)
class Weights:
    """The weights of the subjects of a table."""

    design: SurveyDesign
    """Every row of the data."""
    kept: Mask
    """Which of them are in the table."""
    data: Data
    words: Words

    def size(self, rows: Mask) -> float:
        """The weighted number of these rows of the table."""
        return float(self.design.weights[self.kept][rows].sum())

    def heading(self, rows: Mask) -> int:
        from ._print import rounded

        return int(rounded(self.size(rows), 0))

    def note(self, groups: Mapping[str, Mask]) -> str:
        each = ", ".join(f"{key}: {int(rows.sum())}" for key, rows in groups.items())
        everybody = int(np.any([*groups.values()], axis=0).sum())
        more = f" ({each})" if len(groups) > 1 else ""
        return f"Weighted analysis. Unweighted N = {everybody}{more}."

    # ---- from the table to the design

    def _whole(self, rows: Mask) -> Mask:
        out = np.zeros(len(self.kept), bool)
        out[self.kept] = rows
        return out

    def _spread(self, values: Any, columns: Sequence[str]) -> Any:
        """The values for every row of the data, ``nan`` if one of ``columns`` is empty.

        Such a row is not in the calculation, as in SAS.
        """
        out = np.zeros(len(self.kept))
        out[self.kept] = values
        for name in columns:
            out[self.data.codes(name)[0] < 0] = np.nan
        return out

    def _design(self, errors: bool) -> SurveyDesign:
        """A stratum with one cluster stops only what needs an error."""
        return self.design if errors else replace(self.design, one_cluster="zero")

    # ---- cells

    def numbers(
        self, name: str, x: Any, all_rows: Mask, known: Mask, words: Sequence[str],
        confidence: float,
    ) -> dict[str, Any]:  # fmt: skip
        """What a cell of a column of numbers can show."""
        from .stat import survey as sv

        rows = all_rows & known
        out: dict[str, Any] = {
            "n": self.size(rows), "N": self.size(all_rows),
            "missing": self.size(all_rows & ~known),
            "n unweighted": int(rows.sum()), "N unweighted": int(all_rows.sum()),
        }  # fmt: skip
        whole = out["N"]
        out["missing percent"] = 100 * out["missing"] / whole if whole else None
        asked = {re.sub(" (low|high)$", "", w) for w in words}
        if not rows.any():
            return out
        full, here = self._spread(x, [name]), self._whole(rows)

        def quantile(share: float, word: str = "") -> Answer:
            design = self._design(word in asked)
            return sv.survey_quantile(full, design, share, here, confidence=confidence)

        if asked & {*_OF_MEAN}:
            design = self._design(bool(asked & {"se", "mean ci"}))
            mean = sv.survey_mean(full, design, here, confidence)
            out |= {"mean": mean.estimate, "se": mean.std_error}
            out["mean ci"] = mean.conf_low, mean.conf_high
        if asked & {"sd", "variance", "cv"}:
            sd = sv.survey_sd(full, self._design(False), here)
            out |= {"sd": sd, "variance": sd**2}
            if out.get("mean"):
                out["cv"] = 100 * sd / out["mean"]
        if asked & {"median", "median ci"}:
            median = quantile(0.5, "median ci")
            out |= {"median": median.estimate}
            out["median ci"] = median.conf_low, median.conf_high
        if asked & {"q1", "q3", "iqr"}:
            q1, q3 = quantile(0.25).estimate, quantile(0.75).estimate
            assert q1 is not None and q3 is not None
            out |= {"q1": q1, "q3": q3, "iqr": q3 - q1}
        for word in asked:
            if PERCENTILE.fullmatch(word):
                out[word] = quantile(float(word[1:]) / 100).estimate
        if asked & {*_ENDS}:
            low, high = float(x[rows].min()), float(x[rows].max())
            out |= {"min": low, "max": high, "range": high - low}
        if "sum" in asked:
            out["sum"] = float(self.design.weights[self.kept][rows] @ x[rows])
        return out

    def share(
        self, hit: Mask, base: Mask, columns: Sequence[str], words: Sequence[str],
        confidence: float,
    ) -> tuple[dict[str, Any], float, float]:  # fmt: skip
        """What a cell of a category can show, its count, and what 100% is."""
        from .stat.survey import survey_proportion

        n, out_of = self.size(hit), self.size(base)
        out: dict[str, Any] = {
            "n": n, "N": out_of, "events": n,
            "n unweighted": int(hit.sum()), "N unweighted": int(base.sum()),
            "percent": 100 * n / out_of if out_of else None,
        }  # fmt: skip
        if out_of and any(w.startswith("percent ci") for w in words):
            found = survey_proportion(
                self._spread(hit, columns), self.design, self._whole(base),
                confidence=confidence,
            )  # fmt: skip
            low, high = found.conf_low, found.conf_high
            assert low is not None and high is not None
            out["percent ci"] = 100 * low, 100 * high
        return out, n, out_of

    def notes(self, names: Sequence[str], confidence: float) -> list[str]:
        """How the intervals were made."""
        level = ci(confidence)
        return [
            f"{level} for {many}: {METHODS[f'{word} ci']}."
            for word, many in (
                ("mean", "means"),
                ("median", "medians"),
                ("percent", "percentages"),
            )
            if any(n.startswith(f"{word} ci") for n in names)
        ]

    # ---- what does not work

    def check_question(self, name: str, one_table: bool, twice: bool) -> None:
        if name != "summary":
            raise InputError(
                f"weights= does not work with .{name}(). What works is "
                ".summary(), with .compare() and .p_values(). For others see "
                "ts.stat.survey_design()."
            )
        if not one_table:
            raise InputError(
                "weights= needs everything in one table: the numbers, the groups and "
                "the weights. Join your tables first."
            )
        if twice:
            raise InputError("weights= needs one row for each subject.")

    def check_steps(self, steps: Sequence[Any]) -> None:
        """Words of ``.compare()`` that belong to other data."""
        for step in steps:
            if step.name == "subgroups":
                raise InputError(
                    ".subgroups() does not work with weights. Make a block for each "
                    "part with within=, and then .compare()."
                )
            fits = _COMPARE if step.name == "compare" else _COMPARE | _TEST
            for word, value in step.options.items():
                if value is not None and word not in fits:
                    more = ""
                    if word == "strata":
                        more = " The strata of the sample stand beside weights=."
                    raise InputError(
                        f".{step.name}(): {word}= does not work with weights.{more} "
                        + nearest(word, sorted(fits), "What works")
                    )
            if step.options.get("correct_for") in ("dunnett", "tukey"):
                raise InputError(
                    f'correct_for="{step.options["correct_for"]}" does not work with '
                    'weights. Write correct_for="holm", family="groups".'
                )


def check_words(weights: Weights | None, found: Sequence[Pattern]) -> None:
    """Statistics that exist only with weights, or only without."""
    for p in found:
        for slot in p.slots:
            if weights is None and slot.base in UNWEIGHTED:
                raise InputError(
                    f".stats(): {slot.base.replace(' ', '_')} is for surveys, with "
                    "weights=. Without them n is the unweighted number."
                )
        if weights is None:
            continue
        if p.call is not None:
            raise InputError(
                f".stats(): your function {p.text!r} does not know the weights. "
                + nearest("mean", _NUMBERS, "What works with weights")
            )
        for slot in p.slots:
            if slot.base in ("percent", "events", *CUMULATIVE):
                continue
            if PERCENTILE.fullmatch(slot.base):
                continue
            if slot.base not in _NUMBERS or slot.name.startswith("sd ci"):
                raise InputError(
                    f".stats(): {slot.name!r} does not work with weights. "
                    + nearest(slot.base, _NUMBERS, "What works")
                )


# ---- comparisons


@dataclass(frozen=True)
class Weighted:
    """What a comparison of one row needs."""

    weights: Weights
    kind: str
    """``"numbers"``, ``"share"`` or ``"table"``."""
    values: Any
    """For each row of the table: a number, yes or no, or the number of the level."""
    rows: Callable[[Group], Mask]
    columns: Sequence[str]
    line: bool = False
    """Is 100% the line of the table?"""

    def _read(self, groups: Sequence[Group]) -> tuple[Any, Any]:
        """The values and the number of the group, for every row of the data."""
        if self.line:
            raise InputError(
                'percent_of="row" shows row percentages, and these cannot be '
                'compared. Write percent_of="known".'
            )
        w = self.weights
        group = np.full(len(w.kept), np.nan)
        for i, g in enumerate(groups):
            group[w._whole(self.rows(g))] = i
        return w._spread(self.values, self.columns), group

    def difference(self, name: str, g: Group, ref: Group, confidence: float) -> Answer:
        """``g`` minus ``ref``."""
        from .stat import survey as sv

        if name != "difference":
            more = " Show the mean, too." if name == "median difference" else ""
            raise InputError(
                f".compare(): {name!r} does not work with weights. Write "
                f"'difference (ci)'.{more}"
            )
        x, group = self._read([ref, g])
        if len(np.unique(group[~np.isnan(group)])) < 2:
            return Answer("difference", np.nan)
        if self.kind == "share":
            out = sv.survey_risk_difference(
                x, group, self.weights.design, confidence=confidence
            )
            return out.with_(conf_method="design-based Wald")
        out = sv.survey_t_test(x, group, self.weights.design, confidence=confidence)
        return out.with_(conf_method="design-based t")

    def test(
        self, asked: Any, groups: Sequence[Group], names: Sequence[str], method: Any
    ) -> tuple[Answer, bool]:
        """The test, and whether ``method`` was used."""
        from .stat import survey as sv

        if callable(asked):
            raise InputError(
                ".p_values(): your user-defined function does not know the weights. "
                "Leave it "
                "out."
            )
        design = self.weights.design
        if self.kind != "numbers":
            if asked not in (None, "chi-square"):
                raise InputError(
                    f".p_values(): {asked!r} does not work with weights. Write "
                    "'chi-square', the test of Rao and Scott."
                )
            x, group = self._read(groups)
            own = {} if method is None else {"method": method}
            inside = ~np.isnan(group) & (np.nan_to_num(x) >= 0)
            return sv.survey_chi_square(group, x, design, inside, **own), bool(own)
        x, group = self._read(groups)
        if asked is None and "median" in names and "mean" not in names:
            asked = "wilcoxon"
        if asked in ("wilcoxon", "kruskal-wallis"):
            return sv.survey_rank_test(x, group, design), False
        if asked == "anova" or len(groups) > 2:
            return sv.survey_anova(x, group, design), False
        if len(np.unique(group[~np.isnan(group)])) < 2:
            return Answer("test", p_value=np.nan, method="not estimable"), False
        return sv.survey_t_test(x, group, design), False
