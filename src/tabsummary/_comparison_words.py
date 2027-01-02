"""Read what ``.add_comparison()`` says: ``"difference (90% newcombe ci)"``."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from ._compare import EITHER, MEASURES, TESTS
from ._errors import InputError, bare, nearest
from ._words import _CI, Pattern, read, read_cell

STEP = "add_comparison()"
DIFFERENCE = "difference"
"""Alone it fits means, medians, percentages and rates: each row has its own."""
EXAMPLE = '.add_comparison("difference (ci)", "p-value", reference="Placebo")'


@dataclass(frozen=True)
class Effect:
    """One column of effects."""

    said: str
    name: str
    """``"risk ratio"``, ``"difference at"``."""
    text: str
    """What the user wrote, without the level and the method."""
    cell: Pattern
    """What prints: ``"estimate (ci)"``."""
    time: str | None = None
    """The 90 of ``"difference at 90 (ci)"``."""
    level: float = 0.95
    method: str | None = None

    @property
    def generic(self) -> bool:
        return self.name == DIFFERENCE

    @property
    def sign(self) -> str:
        """``"/"`` for a ratio."""
        return next(m[self.name].sign for m in MEASURES.values() if self.name in m)

    def called(self, name: str) -> str:
        """The measure with its time. A difference can be one of medians."""
        return f"{name} {self.time}" if self.time else name


@dataclass(frozen=True)
class Asked:
    """All words in front of ``reference=``."""

    effects: tuple[Effect, ...] = ()
    p: bool = False
    interaction: bool = False
    adjusted: tuple[Pattern, ...] = ()
    """The rows of ``"adjusted mean (se)"``."""


_NAMES = sorted({name for own in MEASURES.values() for name in own}, key=len)[::-1]
_P = {"p", "pval", "pvals", "pvalue", "pvalues"}
_INTERACTION = {f"interaction{p}" for p in _P} | {"pforinteraction", "interaction"}
_TIMED = re.compile(
    r"(difference at|mean time difference to|mean time ratio to|mean time to)"
    r"\s+(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
_ADJUSTED = re.compile(r"\badjusted[ _-]means?\b", re.IGNORECASE)
_OTHER_NAMES = {
    r"risk diff\w*|rd": "difference",
    r"(mean|ls ?means?|percentage|rate of) diff\w*": "difference",
    r"diff": "difference",
    r"geometric mean ratio|gmr|ratio of geometric means": "mean ratio",
    r"hazard|hr": "hazard ratio",
    r"relative risk|risk|rr": "risk ratio",
    r"odds|or": "odds ratio",
    r"smd|std\.? diff\w*|standardi[sz]ed mean difference": "standardized difference",
    r"hodges[- ]lehmann\w*": "median difference",
    r"(ls ?means?|least squares means?|emmeans?)": "adjusted mean",
}
"""What people write, and the name here."""

METHODS: dict[str, tuple[str, ...]] = {
    "difference": (
        "newcombe", "newcombe corrected", "miettinen-nurminen", "mee", "wald",
        "wald corrected", "agresti-caffo", "hauck-anderson", "exact", "exact plain",
    ),
    "risk ratio": ("log", "miettinen-nurminen", "koopman"),
    "odds ratio": ("log", "exact", "mid-p", "miettinen-nurminen"),
    "rate difference": ("miettinen-nurminen", "normal"),
    "rate ratio": ("log", "exact", "exact by likelihood", "mid-p"),
    "median difference": ("asymptotic", "exact"),
}  # fmt: skip
"""The first one is taken if nothing is written."""
INSIDE_STRATA: dict[str, tuple[str, ...]] = {
    "difference": (
        "mantel-haenszel", "miettinen-nurminen", "miettinen-nurminen cmh weights",
        "newcombe", "minimum risk", "minimum risk uncorrected", "summary score",
    ),
    "odds ratio": ("mantel-haenszel", "exact"),
}  # fmt: skip
OF_MEANS = ("welch", "pooled")
"""The interval of a difference in means: with one variance for both, or two."""
PAIRED = ("newcombe", "tango", "wald")

PAIRED_TESTS = {
    "paired t test": "numbers", "signed rank": "numbers", "mcnemar": "table",
}  # fmt: skip
"""For treatments that share subjects, and the kind of the rows."""
_TESTS = {
    **{bare(name): name for own in TESTS.values() for name in own},
    **{bare(name): name for name in PAIRED_TESTS},
    "ttest": "t test", "welch": "t test", "welchttest": "t test", "ttest2": "t test",
    "chisquared": "chi-square", "chi2": "chi-square", "chisq": "chi-square",
    "pearson": "chi-square", "fisherexact": "fisher", "fishersexact": "fisher",
    "fishers": "fisher", "fisherorchisquare": EITHER,
    "mannwhitney": "wilcoxon", "mannwhitneyu": "wilcoxon",
    "wilcoxonranksum": "wilcoxon", "ranksum": "wilcoxon", "pairedt": "paired t test",
    "pairedttest": "paired t test", "wilcoxonsignedrank": "signed rank",
    "mcnemars": "mcnemar", "kruskal": "kruskal-wallis", "f": "anova",
}  # fmt: skip


def _flat(words: Sequence[Any]) -> list[Any]:
    out: list[Any] = []
    for one in words:
        out += _flat(one) if isinstance(one, list | tuple) else [one]
    return out


def read_words(words: Sequence[Any], strata: bool) -> Asked:
    """``strata``: is there ``strata=``? Its intervals have other methods."""
    said = _flat(words)
    if not said:
        raise InputError(f"{STEP}: say what to compare, for example {EXAMPLE}.")
    p = interaction = False
    effects: list[Effect] = []
    adjusted: list[Pattern] = []
    for one in said:
        if not isinstance(one, str) or not one.strip():
            raise InputError(
                f'{STEP}: write a comparison as text, "difference (ci)", not {one!r}.'
            )
        name = bare(one)
        if name in _P:
            p = True
        elif name in _INTERACTION:
            interaction = True
        elif _ADJUSTED.search(one):
            adjusted.append(_adjusted(one))
        else:
            effects.append(_effect(one, strata))
    texts = [effect.said for effect in effects]
    if twice := next((x for i, x in enumerate(texts) if x in texts[:i]), None):
        raise InputError(f"{STEP}: {twice!r} is listed twice.")
    return Asked(tuple(effects), p, interaction, tuple(adjusted))


def _adjusted(text: str) -> Pattern:
    """``"adjusted mean (se)"``: a row of its own."""
    cell = read_cell(_ADJUSTED.sub("mean", text), STEP, "mean")
    if any(slot.base not in ("mean", "se") for slot in cell.slots):
        raise InputError(
            f"{STEP}: {text!r} does not work. An adjusted mean has only its se and "
            'ci: "adjusted mean (se)" or "adjusted mean (ci)".'
        )
    label = cell.own_label
    if label is None:
        label = cell.label(cell.level or 0.95)
        label = f"Adjusted {label[:1].lower()}{label[1:]}"
    return replace(cell, own_label=label)


def _effect(said: str, strata: bool) -> Effect:
    text = " ".join(said.replace("_", " ").split())
    name, time, end = _named(text)
    rest = text[end:]
    if re.search(r"(?i)(?<!-)\bp(-value)?\b(?!-)", rest):
        raise InputError(
            f"{STEP}: {said!r} asks for a p-value too. It has a column of its own: "
            f'write "{text[:end]} (ci)", "p-value".'
        )
    level, method = 0.95, None

    def take(found: re.Match[str]) -> str:
        nonlocal level, method
        if found[1]:
            level = float(found[1]) / 100
            if not 0.5 <= level < 1:
                raise InputError(
                    f"{STEP}: {found[1]}% in {said!r} is no level of an interval. "
                    "Write for example 90% or 97.5%."
                )
        method = " ".join(found[2].lower().split()) or None
        return "ci"

    rest = _CI.sub(take, rest)
    if method is not None:
        _check_method(said, name, method, strata)
    try:
        cell = read(f"estimate{rest}", "estimate", STEP)
    except InputError as error:
        raise InputError(
            f"{STEP}: {rest.strip()!r} in {said!r} is not clear. Behind the name "
            f'stand its interval or its standard error: "{name} (ci)", "{name} (se)".'
        ) from error
    shown = f"{name} {time}" if time else name
    return Effect(said, name, f"{shown}{rest}", cell, time, level, method)


def _named(text: str) -> tuple[str, str | None, int]:
    """The name of the measure, its time, and where both end."""
    before = text.partition(" (")[0]
    if found := _TIMED.search(text):
        name = found[1].lower().replace("time to", "time difference to")
        if found.start() == 0:
            return name, found[2], found.end()
    for name in _NAMES:
        if text.lower().startswith(name) and not re.match(
            r"[\w-]| (at|to|in|of)\b", text[len(name) :]
        ):
            if name.endswith((" at", " to")):
                raise InputError(
                    f'{STEP}: {text!r} needs its time. Write "{name} 12 (ci)".'
                )
            return name, None, len(name)
    for other, name in _OTHER_NAMES.items():
        if re.fullmatch(other, before.strip(), re.IGNORECASE):
            raise InputError(
                f'{STEP}: {before!r} is written "{name}" here. Write '
                f'"{name}{text[len(before) :] or " (ci)"}".'
            )
    known = [*reversed(_NAMES), "p-value", "adjusted mean", "interaction p-value"]
    raise InputError(
        f"{STEP}: {text!r} names no comparison. " + nearest(before, known, "It knows")
    )


def _check_method(said: str, name: str, method: str, strata: bool) -> None:
    known = (INSIDE_STRATA if strata else METHODS).get(name, ())
    known += PAIRED if name == DIFFERENCE and not strata else ()
    known += OF_MEANS if name in (DIFFERENCE, "mean ratio") else ()
    if method in known:
        return
    if not known:
        raise InputError(
            f"{STEP}: {method!r} in {said!r} is no method. This interval has only "
            f'one: write "{name} (ci)".'
        )
    where = " with strata=" if strata else ""
    raise InputError(
        f"{STEP}: {method!r} in {said!r} is no method of this interval{where}. "
        + nearest(method, dict.fromkeys(known), "There are")
    )


# ---- tests


def _test(one: Any) -> Any:
    """The name of a test, as in `_compare.TESTS`."""
    if one is False or callable(one):
        return one
    said = re.sub("['\u2019]", "", bare(one)) if isinstance(one, str) else ""
    name = _TESTS.get(said) or _TESTS.get(said.removesuffix("test"))
    if name is None:
        if said in ("pooledttest", "studentttest", "studentsttest"):
            raise InputError(
                f'{STEP}: for {one!r} write tests="anova". With two treatments it is '
                "the t test with one variance for both."
            )
        known = dict.fromkeys(_TESTS.values())
        raise InputError(
            f"{STEP}: there is no test {one!r}. "
            + nearest(str(one), known, "Write one of")
        )
    return name


Tests = Mapping[str, Any] | tuple[Any, ...]


def read_tests(tests: Any) -> Tests:
    """A name, a list of names, a function, or one of them for each variable."""
    if tests is None:
        return ()
    if isinstance(tests, Mapping):
        if not tests:
            raise InputError(f'{STEP}: tests={{}} is empty. Write {{"age": "anova"}}.')
        for name in tests:
            if not isinstance(name, str):
                raise InputError(f"{STEP}: tests= needs a variable, not {name!r}.")
        return {name: _test(one) for name, one in tests.items()}
    out = tuple(_test(one) for one in _flat([tests]))
    if False in out:
        raise InputError(
            f'{STEP}: tests=False says nothing. Leave "p-value" out, or name the '
            'column without a p-value: tests={"age": False}.'
        )
    first: dict[str, Any] = {}
    for one in out:
        kind = "" if callable(one) else kinds_of_test(one)[0]
        if first.setdefault(kind, one) is not one or ("" in first and len(out) > 1):
            raise InputError(
                f"{STEP}: tests= has two tests for the same kind of rows. Write one "
                'for each variable: tests={"age": "anova", "bmi": "wilcoxon"}.'
            )
    return out


def kinds_of_test(one: Any) -> list[str]:
    """The kinds of rows that a test is for. The Wilcoxon test is first for numbers."""
    if one in PAIRED_TESTS:
        return [PAIRED_TESTS[one]]
    return [kind for kind, own in TESTS.items() if one in own]
