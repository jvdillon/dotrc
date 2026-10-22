#!/usr/bin/env python3
"""Tests for the bc function library found as `bc` on PATH, run in one warm process."""

from collections.abc import Iterator
from pathlib import Path

import math
import os
import re
import shutil
import subprocess
import sys

import pytest


_END = "__bc_test_end__"
_PHI = (1 + 5**0.5) / 2


class Bc:
    """A warm `bc` process, loaded with the library, evaluating one input at a time."""

    def __init__(self, proc: subprocess.Popen[str]) -> None:
        self._proc = proc

    def lines(self, expr: str, scale: int = 20) -> list[str]:
        """Evaluate `expr` at `scale`; fail if it leaks a changed scale or ibase."""
        stdin, stdout = self._proc.stdin, self._proc.stdout
        assert stdin is not None
        assert stdout is not None
        stdin.write(
            f'ibase=A\nscale={scale}\n{expr}\nprint scale, " ", ibase, "\\n{_END}\\n"\n',
        )
        stdin.flush()
        out = []
        for line in iter(stdout.readline, ""):
            if line == f"{_END}\n":
                break
            out.append(line.rstrip("\n"))
        else:
            pytest.fail(f"bc exited while evaluating {expr!r}: {out}")
        state = out.pop()
        assert state == f"{scale} 10", f"{expr!r} leaked scale/ibase: {state!r}"
        return out

    def values(self, expr: str, scale: int = 20) -> list[float]:
        """Evaluate `expr`; fail unless every output line is a number."""
        out = self.lines(expr, scale=scale)
        if not all(re.fullmatch(r"-?\d*\.?\d+", line) for line in out):
            pytest.fail(f"{expr!r} printed non-numeric output: {out}")
        return [float(line) for line in out]


@pytest.fixture(scope="module")
def bc_lib() -> Path:
    path = shutil.which("bc")
    assert path is not None
    return Path(path).resolve()


@pytest.fixture(scope="module")
def bc(bc_lib: Path) -> Iterator[Bc]:
    env = {k: v for k, v in os.environ.items() if k != "BC_ENV_ARGS"}
    with subprocess.Popen(  # noqa: S603 -- the bc library resolved from PATH; no shell.
        [str(bc_lib)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env={**env, "BC_LINE_LENGTH": "0"},
    ) as proc:
        yield Bc(proc)
        assert proc.stdin is not None
        proc.stdin.close()


def _fib(x: float) -> float:
    return _lucas_like(x, sign=-1) / 5**0.5


def _lucas(x: float) -> float:
    return _lucas_like(x, sign=1)


def _lucas_like(x: float, sign: int) -> float:
    return float(_PHI**x + sign * math.cos(math.pi * x) * _PHI**-x)


def _softmax(xs: list[float]) -> list[float]:
    total = sum(math.exp(x) for x in xs)
    return [math.exp(x) / total for x in xs]


_LSE_123 = math.log(sum(math.exp(x) for x in (1, 2, 3)))

# (expr, expected): each output line of `expr` must match to ~1e-12.
_CASES: list[tuple[str, float | tuple[float, ...]]] = [
    # Constants.
    ("pi()", math.pi),
    ("pi", math.pi),
    ("e", math.e),
    # Integer / rounding.
    ("mod(-7, 3)", 2),
    ("mod(7, -3)", -2),
    ("mod(6, 3)", 0),
    ("floor(-2.5)", -3),
    ("floor(2.5)", 2),
    ("ceil(-2.5)", -2),
    ("ceil(2.5)", 3),
    ("int(-2.5)", -2),
    ("frac(-2.25)", 0.75),
    ("abs(-3)", 3),
    ("sign(-2)", -1),
    ("sign(0)", 0),
    ("sign(5)", 1),
    ("min(2, -1)", -1),
    ("max(2, -1)", 2),
    ("round_up(7, 5)", 10),
    ("round_down(7, 5)", 5),
    ("round(7, 5)", 5),
    ("round(8, 5)", 10),
    ("int_remainder(-7, 3)", math.fmod(-7, 3)),
    ("remainder(-7, 3)", math.fmod(-7, 3)),
    ("remainder(-7.5, 3)", math.fmod(-7.5, 3)),
    ("remainder(7.5, 3)", math.fmod(7.5, 3)),
    ("int_gcd(12, 8)", 4),
    ("int_gcd(12, -8)", 4),
    ("gcd(12, -8)", 4),
    ("gcd(-12, 8)", 4),
    ("gcd(1.5, 2.5)", 0.5),
    ("int_lcm(4, 6)", 12),
    ("int_lcm(4, -6)", 12),
    ("lcm(4, 6)", 12),
    ("lcm(4, -6)", 12),
    ("oddpart(24)", 3),
    ("evenpart(24)", 8),
    ("isqrt(17)", 4),
    ("copysign(3, -1)", -3),
    ("copysign(-3, 1)", 3),
    # Trig.
    ("sin(1)", math.sin(1)),
    ("cos(1)", math.cos(1)),
    ("tan(1)", math.tan(1)),
    ("sec(1)", 1 / math.cos(1)),
    ("csc(1)", 1 / math.sin(1)),
    ("cot(1)", 1 / math.tan(1)),
    ("atan(1)", math.atan(1)),
    ("asin(0.5)", math.asin(0.5)),
    ("asin(-1)", -math.pi / 2),
    ("acos(0.5)", math.acos(0.5)),
    ("asec(2)", math.acos(0.5)),
    ("asec(-2)", math.acos(-0.5)),
    ("acsc(2)", math.asin(0.5)),
    ("acsc(-2)", math.asin(-0.5)),
    ("acot(2)", math.atan(0.5)),
    ("atan2(1, -1)", math.atan2(1, -1)),
    ("atan2(-1, -1)", math.atan2(-1, -1)),
    ("atan2(1, 0)", math.atan2(1, 0)),
    ("atan2(0, -1)", math.atan2(0, -1)),
    ("acot2(-1, 1)", math.atan2(1, -1)),
    ("hypot(3, 4)", 5),
    ("hypot3(2, 3, 6)", 7),
    ("degrees(4 * a(1))", 180),
    ("radians(180)", math.pi),
    # Hyperbolic.
    ("sinh(1)", math.sinh(1)),
    ("cosh(1)", math.cosh(1)),
    ("tanh(1)", math.tanh(1)),
    ("sech(1)", 1 / math.cosh(1)),
    ("csch(1)", 1 / math.sinh(1)),
    ("coth(1)", 1 / math.tanh(1)),
    ("asinh(2)", math.asinh(2)),
    ("asinh(-(10^10))", math.asinh(-1e10)),
    ("acosh(2)", math.acosh(2)),
    ("atanh(0.5)", math.atanh(0.5)),
    ("asech(0.5)", math.acosh(2)),
    ("acsch(2)", math.asinh(0.5)),
    ("acsch(-2)", math.asinh(-0.5)),
    ("acoth(2)", math.atanh(0.5)),
    ("gudermann(1)", 2 * math.atan(math.tanh(0.5))),
    ("agudermann(1)", math.atanh(math.sin(1))),
    ("besselj(0, 1)", 0.765_197_686_557_966_6),
    ("besselj(1, 2)", 0.576_724_807_756_873_4),
    # Exponential / logs.
    ("exp(1)", math.e),
    ("log(10)", math.log(10)),
    ("log10(1000)", 3),
    ("log2(8)", 3),
    ("log2(10)", math.log2(10)),
    ("logb(2, 32)", 5),
    ("logb(0.5, 8)", -3),
    ("logb(-2, -8)", 3),
    ("logb(-2, 16)", 4),
    ("int_logb(2, 1024)", 10),
    ("int_logb(10, 999)", 2),
    ("pow(2, 10)", 1024),
    ("pow(2.5, 1.5)", 2.5**1.5),
    ("pow(0.5, -1.5)", 0.5**-1.5),
    ("pow(-8, 1/3)", -2),
    ("pow(-8, 2/3)", 4),
    ("root(27, 3)", 3),
    ("root(2, 2)", 2**0.5),
    ("cbrt(-27)", -3),
    ("expm1(10^-5)", math.expm1(1e-5)),
    ("expm1(1)", math.expm1(1)),
    ("log1p(10^-5)", math.log1p(1e-5)),
    ("log1p(1)", math.log1p(1)),
    ("log1mexp(-1)", math.log(-math.expm1(-1))),
    ("log1mexp(-0.1)", math.log(-math.expm1(-0.1))),
    ("xlogy(0, 0)", 0),
    ("xlogy(2, 3)", 2 * math.log(3)),
    ("expit(0)", 0.5),
    ("expit(2)", 1 / (1 + math.exp(-2))),
    ("logit(0.25)", math.log(1 / 3)),
    ("id_frac_(4)", 0),
    ("id_frac_(5)", 1),
    ("id_frac_(2/3)", 0),
    ("id_frac_(1/3)", 1),
    ("id_frac_(1/2)", 2),
    # Lambert W.
    ("lambertw0(1)", 0.567_143_290_409_783_8),
    ("lambertw0(-0.1)", -0.111_832_559_158_962_97),
    ("lambertw_1(-0.1)", -3.577_152_063_957_297),
    ("w(1)", 0.567_143_290_409_783_8),
    ("powroot(27)", 3),
    # Fibonacci / Lucas.
    ("fibonacci(10)", 55),
    ("fibonacci(-3)", 2),
    ("fibonacci(2.5)", _fib(2.5)),
    ("inverse_fibonacci(55)", 10),
    ("inverse_fibonacci(fibonacci(7.5))", 7.5),
    ("lucas(5)", 11),
    ("lucas(2.5)", _lucas(2.5)),
    ("inverse_lucas(11)", 5),
    ("inverse_lucas(lucas(4.5))", 4.5),
    # Factorials.
    ("factorial(5)", 120),
    ("factorial(0.5)", math.gamma(1.5)),
    ("factorial(2.5)", math.gamma(3.5)),
    ("factorial(-0.5)", math.gamma(0.5)),
    ("logfactorial(10)", math.lgamma(11)),
    ("logfactorial(0.5)", math.lgamma(1.5)),
    ("int_permutation(5, 2)", 20),
    ("int_permutation(2, 5)", 0),
    ("permutation(5, 2)", 20),
    ("int_combination(5, 2)", 10),
    ("int_combination(2, 5)", 0),
    ("combination(5, 2)", 10),
    ("int_multifactorial(3, 10)", 280),
    ("semifactorial(5)", 15),
    ("semifactorial(-3)", -1),
    ("lgamma(0.5)", math.lgamma(0.5)),
    ("lgamma(10)", math.lgamma(10)),
    ("lgamma(-0.5)", math.lgamma(-0.5)),
    ("gamma(5)", 24),
    ("gamma(0.5)", math.gamma(0.5)),
    # Figurate numbers.
    ("tri(4)", 10),
    ("trirt(10)", 4),
    ("tri_step_(6, 1)", 10),
    ("tri_succ(6)", 10),
    ("tri_pred(6)", 3),
    ("poly(5, 3)", 12),
    ("inverse_poly(5, 12)", 3),
    ("converse_poly(3, 12)", 5),
    # Means, error function, integration.
    ("arigeomean(1, 2)", 1.456_791_031_046_906_8),
    ("erf(1)", math.erf(1)),
    ("erf(-0.5)", math.erf(-0.5)),
    ("erf(5.9)", math.erf(5.9)),
    ("erfc(1)", math.erfc(1)),
    ("normcdf(0, 0, 1)", 0.5),
    ("normcdf(1, 0, 1)", 0.5 * math.erfc(-1 / 2**0.5)),
    ("define f(x) { return x^3 }\nsimpson(0, 2, 4)", 4),
    # Arrays.
    ("z = arange(q[], 3, 1, 2); q[0]; q[1]; q[2]", (1, 3, 5)),
    ("z = arr3(3, 1, 2); z = aprint(arr_[], 3)", (3, 1, 2)),
    ("z = arr2(3, 4); anorm(arr_[], 2)", 5),
    ("z = arr3(3, 1, 2); z = asort(arr_[], 3); z = aprint_()", (1, 2, 3)),
    ("z = arr3(3, 1, 2); z = aargsort(i[], arr_[], 3); i[0]; i[1]; i[2]", (1, 2, 0)),
    ("z = arr5(1, 1, 2, 2, 3); auniq(arr_[], 5)", 3),
    ("z = arr3(1, 2, 3); z = acumsum(arr_[], 3); z = aprint_()", (1, 3, 6)),
    ("z = arr3(1, 2, 3); alogsumexp(arr_[], 3)", _LSE_123),
    (
        "z = arr3(1, 2, 3); z = asoftmax(arr_[], 3); z = aprint_()",
        tuple(_softmax([1, 2, 3])),
    ),
    (
        "z = arr3(1, 2, 3); z = alog_softmax(arr_[], 3); z = aprint_()",
        tuple(x - _LSE_123 for x in (1, 2, 3)),
    ),
    (
        "z = arr3(1, 2, 3); z = alog_softmax(arr_[], 3); aentropy(arr_[], 3)",
        -sum(p * math.log(p) for p in _softmax([1, 2, 3])),
    ),
    ("z = arr3(9, 9, 9); z = arange_(1, 2); z = aprint_()", (1, 3, 5)),
    ("z = arr2(3, 4); anorm_()", 5),
    ("z = arr3(3, 1, 2); z = asort_(); z = aprint_()", (1, 2, 3)),
    ("z = arr3(3, 1, 2); z = aargsort_(i[]); i[0]; i[1]; i[2]", (1, 2, 0)),
    ("z = arr5(1, 1, 2, 2, 3); auniq_(); z = aprint_()", (3, 1, 2, 3)),
    ("z = arr3(1, 2, 3); z = acumsum_(); z = aprint_()", (1, 3, 6)),
    ("z = arr3(1, 2, 3); alogsumexp_()", _LSE_123),
    ("z = arr3(1, 2, 3); z = asoftmax_(); z = aprint_()", tuple(_softmax([1, 2, 3]))),
    (
        "z = arr3(1, 2, 3); z = alog_softmax_(); z = aprint_()",
        tuple(x - _LSE_123 for x in (1, 2, 3)),
    ),
    (
        "z = arr3(1, 2, 3); z = alog_softmax_(); aentropy_()",
        -sum(p * math.log(p) for p in _softmax([1, 2, 3])),
    ),
    *[
        (
            f"arr{n}({', '.join(map(str, range(1, n + 1)))}); z = aprint_()",
            (n, *range(1, n + 1)),
        )
        for n in range(1, 21)
    ],
]

# (expr, expected, rel): approximations, checked to their own accuracy.
_APPROX_CASES = [
    ("gosper(10)", math.lgamma(11), 1e-4),
    ("gfactorial(10)", math.gamma(11), 1e-4),
    ("nemes(10)", math.lgamma(11), 1e-8),
    ("nemfactorial(10)", math.gamma(11), 1e-8),
    ("factorial(2.3)", math.gamma(3.3), 1e-8),
    ("logfactorial(2.3)", math.lgamma(3.3), 1e-8),
    ("semifactorial(0.5)", 2**0.75 * math.gamma(1.25) / math.pi**0.5, 1e-8),
    ("inverse_factorial(120)", 5, 1e-3),
    ("inverse_factorial(factorial(1.5))", 1.5, 1e-3),
]

# Domain errors: the library prints a message beginning with "error:".
_ERROR_CASES = [
    "csc(0)",
    "cot(0)",
    "asin(2)",
    "acos(2)",
    "asec(0.5)",
    "acsc(0.5)",
    "acosh(0.5)",
    "atanh(1)",
    "asech(2)",
    "acsch(0)",
    "acoth(0.5)",
    "log(-1)",
    "logb(2, -8)",
    "logit(1)",
    "lambertw0(-1)",
    "lambertw_1(1)",
    "factorial(-1)",
    "lgamma(-1)",
    "log1p(-1)",
    "log1mexp(1)",
    "isqrt(-1)",
    "pow(-8, 1/2)",
    "inverse_lucas(-2)",
]

# Calls that must restore a caller's non-decimal ibase.
_IBASE_CASES = ["factorial(0.4)", "factorial(-1)", "logfactorial(0.4)", "round(7, 5)"]


@pytest.mark.parametrize(("expr", "expected"), _CASES)
def test_value(bc: Bc, expr: str, expected: float | tuple[float, ...]) -> None:
    want = list(expected) if isinstance(expected, tuple) else [expected]
    assert bc.values(expr) == pytest.approx(want, rel=1e-12, abs=1e-15)


@pytest.mark.parametrize(("expr", "expected", "rel"), _APPROX_CASES)
def test_approximation(bc: Bc, expr: str, expected: float, rel: float) -> None:
    assert bc.values(expr) == pytest.approx([expected], rel=rel)


@pytest.mark.parametrize("expr", _ERROR_CASES)
def test_domain_error(bc: Bc, expr: str) -> None:
    assert bc.lines(expr)[0].startswith("error:")


@pytest.mark.parametrize("call", _IBASE_CASES)
def test_restores_ibase(bc: Bc, call: str) -> None:
    out = bc.lines(f"ibase=16; z = {call}; o = ibase; ibase=A; o")
    assert out[-1] == "16"


def test_lambertw_satisfies_definition(bc: Bc) -> None:
    for x in (-0.3, -0.1, 0.5, 10):
        assert bc.values(f"t = w({x}); t * e(t)") == pytest.approx([x], rel=1e-12)


def test_every_function_is_tested(bc_lib: Path) -> None:
    defined = set(re.findall(r"^define (\w+)\(", bc_lib.read_text(), re.MULTILINE))
    exprs = [e for e, _ in _CASES] + [e for e, _, _ in _APPROX_CASES]
    called = set(re.findall(r"(\w+)\(", " ".join(exprs + _ERROR_CASES)))
    assert defined - called == set()


if __name__ == "__main__":
    raise SystemExit(
        pytest.main(
            [
                __file__,
                "-v",
                "-s",
                "-W",
                "ignore::pytest.PytestAssertRewriteWarning",
                *sys.argv[1:],
            ],
        ),
    )
