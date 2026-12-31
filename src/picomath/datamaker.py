"""Data maker (plan Step 4): templates -> (hidden request, hidden command).
Values always appear in the request in slot order, so @i@ in the command
template becomes Ni. Validation holds out whole templates. The human set
(separate phrases, Step 3) is never written into train/val."""
import argparse
import hashlib
import json
import math
import random
import re
import sys
from pathlib import Path

from .calculator import COMMANDS
from .config import ROOT
from .hiding import hide, restore

TEMPLATES = []  # (tid, cmd, phrases, gen) gen(rng) -> (numbers, request, command_template with @i@)


def T(cmd, phrases, gen):
    TEMPLATES.append((f"{cmd}-{len([t for t in TEMPLATES if t[1]==cmd])}", cmd, phrases, gen))


def _nums(rng, lo, hi, n):
    return [str(rng.randint(lo, hi)) for _ in range(n)]


def _cmd(cmd, slots, sep=", "):
    return cmd + " " + sep.join(f"@{i}@" for i in range(slots))


def _simple(cmd, phrases, n=2, lo=2, hi=99, sep=", "):
    def gen(rng):
        v = _nums(rng, lo, hi, n)
        return v, _pick(rng, phrases).format(*v), _cmd(cmd, n, sep)
    T(cmd, phrases, gen)


def _pick(rng, xs):
    return xs[rng.randrange(len(xs))]


def _expr(rng, kind):
    """Returns (numbers, expr_text, expr_template_with_@i@)."""
    a, b = rng.randint(2, 12), rng.randint(2, 9)
    table = {
        "diff_poly": ([str(a), str(b)], f"x^{a}+{b}x", "x^@0@+@1@x"),
        "quad": ([str(a), str(b)], f"x^2-{a}x+{b}", "x^2-@0@x+@1@"),
        "frac": ([str(a * a), str(a)], f"(x^2-{a*a})/(x-{a})", "(x^2-@0@)/(x-@1@)"),
        "trig": ([str(a)], f"sin({a}x)", "sin(@0@x)"),
        "lin": ([str(a), str(b)], f"{a}x+{b}", "@0@x+@1@"),
        "pow": ([str(a), str(b)], f"x^{a}*{b}", "x^@0@*@1@"),
    }
    return table[kind]


# --- arithmetic / number theory (simple numeric) ---
_simple("percent", ["what is {0}% of {1}", "calculate {0} percent of {1}", "{0}% of {1} is what", "find {0}% of {1}", "how much is {0} percent of {1}"], lo=1, hi=500)
_simple("root", ["what is the square root of {0}", "find sqrt({0})", "root of {0}"], n=1, lo=4, hi=10000)
_simple("change", ["what is the percentage change from {0} to {1}", "percent change from {0} to {1}", "how much did it change from {0} to {1} in percent"], lo=10, hi=900)
_simple("divmod", ["divide {0} by {1} give remainder", "{0} divided by {1}, remainder please", "what is {0} mod {1} with quotient"], lo=7, hi=999)
def _round_gen(rng):
    a, b, p = rng.randint(1, 99), rng.randint(10, 99), rng.randint(1, 3)
    return [f"{a}.{b}", str(p)], _pick(rng, ["round {0}.{1} to {2} decimal places", "what is {0}.{1} rounded to {2} decimal places"]).format(a, b, p), "round @0@, @1@"


T("round", ["round {0}.{1} to {2} decimal places"], _round_gen)
def _digits_gen(rng):
    n = rng.randint(3, 50)
    return [str(n)], _pick(rng, ["give pi to {0} decimal places", "digits of pi, {0} places"]).format(n), "digits pi, @0@"


T("digits", ["give pi to {0} decimal places"], _digits_gen)
_simple("isprime", ["is {0} a prime number", "check if {0} is prime", "is {0} prime"], n=1, lo=2, hi=500)
_simple("factorint", ["factor {0} into primes", "prime factorisation of {0}", "factorise {0}"], n=1, lo=12, hi=5000)
_simple("divisors", ["list divisors of {0}", "what divides {0}", "all factors of {0}"], n=1, lo=6, hi=2000)
_simple("gcd", ["gcd of {0} and {1}", "highest common factor of {0} and {1}", "greatest common divisor of {0}, {1}"], lo=4, hi=500)
_simple("lcm", ["LCM of {0} and {1}", "lowest common multiple of {0} and {1}", "least common multiple of {0}, {1}"], lo=3, hi=200)
_simple("nextprime", ["next prime after {0}", "prime after {0}"], n=1, lo=10, hi=500)
_simple("powmod", ["compute {0}^{1} mod {2}", "{0} to the power {1} modulo {2}"], n=3, lo=2, hi=100)
def _modinv_gen(rng):
    m = rng.choice([7, 9, 11, 13, 17, 19, 23, 26, 100, 97])
    a = rng.choice([x for x in range(2, m) if math.gcd(x, m) == 1]) if m > 3 else 2
    return [str(a), str(m)], _pick(rng, ["inverse of {0} modulo {1}", "modular inverse of {0} mod {1}"]).format(a, m), "modinv @0@, @1@"


T("modinv", ["inverse of {0} modulo {1}"], _modinv_gen)


def _base_gen(rng):
    n, b = rng.randint(5, 5000), rng.randint(2, 16)
    return [str(n), str(b)], _pick(rng, ["write {0} in base {1}", "convert {0} to base {1}"]).format(n, b), "base @0@, @1@"


T("base", ["write {0} in base {1}"], _base_gen)
_simple("factorial", ["{0} factorial", "factorial of {0}", "what is {0}!"], n=1, lo=2, hi=20)
_simple("fib", ["fibonacci number {0}", "the {0}th fibonacci number", "fib({0})"], n=1, lo=2, hi=60)


def _calc_gen(rng):
    a, b, c, d, e = _nums(rng, 2, 50, 5)
    # every plain operator shape must appear: a bare a+b was missing entirely
    # (model then guessed * / ^ for it, while val_acc still read 1.0000 on its subset)
    exprs = [(f"{a}*{b}", "@0@*@1@"), (f"{a}+{b}", "@0@+@1@"), (f"{a}-{b}", "@0@-@1@"),
             (f"{a}/{b}", "@0@/@1@"), (f"{a}^{b}", "@0@^@1@"),
             (f"{a}/{b}+{c}", "@0@/@1@+@2@"), (f"{a}+{b}*{c}", "@0@+@1@*@2@"),
             (f"{a}*{b}+{c}", "@0@*@1@+@2@"), (f"({a}+{b})/{c}", "(@0@+@1@)/@2@"),
             (f"({a}+{b})*{c}", "(@0@+@1@)*@2@"),
             # longer chains (up to 5 numbers): a 3-number ceiling made the model truncate/drop terms
             (f"{a}+{b}+{c}+{d}+{e}", "@0@+@1@+@2@+@3@+@4@"),
             (f"{a}+{b}-{c}+{d}", "@0@+@1@-@2@+@3@"),
             (f"{a}*{b}*{c}*{d}", "@0@*@1@*@2@*@3@"),
             (f"{a}+{b}+{c}+{d}", "@0@+@1@+@2@+@3@")]
    kind = rng.randrange(len(exprs))
    text, tmpl = exprs[kind]
    used = re.findall(r"\d+", text)
    return used, _pick(rng, ["calculate {0}", "compute {0}", "what is {0}", "evaluate {0}"]).format(text), f"calc {tmpl}"


T("calc", ["calculate {0}", "compute {0}", "what is {0}", "evaluate {0}"], _calc_gen)


def _rootn_gen(rng):
    a, n = rng.randint(2, 20), rng.randint(2, 5)
    if rng.random() < 0.5:
        return [str(n), str(a ** n)], f"{n}th root of {a ** n}", "root @1@, @0@"
    return [str(n), str(a ** n)], f"what is the {n}th root of {a ** n}", "root @1@, @0@"


T("root", ["what is the {1}th root of {0}", "{1}th root of {0}"], _rootn_gen)


# --- algebra ---
def _mk_expr_cmd(cmd, phrases, kind, suffix=""):
    def gen(rng):
        nums, text, tmpl = _expr(rng, kind)
        return nums, _pick(rng, phrases).format(text), f"{cmd} {tmpl}{suffix}"
    T(cmd, phrases, gen)


_mk_expr_cmd("simplify", ["simplify {0}", "can you simplify {0}", "reduce {0}"], "frac")
_mk_expr_cmd("simplify", ["simplify {0}", "tidy up {0}"], "trig", "")
_mk_expr_cmd("expand", ["expand {0}", "multiply out {0}"], "pow")
_mk_expr_cmd("factor", ["factorise {0}", "factor {0}"], "quad")
_mk_expr_cmd("expand", ["expand {0}", "open up {0}"], "lin")


def _sub_gen(rng):
    a = rng.randint(2, 12)
    return [str(a), str(rng.randint(2, 9))], _pick(rng, ["put x={1} into x^2+{0}", "substitute x={1} in x^2+{0}", "evaluate x^2+{0} at x={1}"]).replace("{0}", "@@").format() if False else \
        (lambda p: p)(_pick(rng, ["put x=PLACEHOLDER into x^2+{0}", "substitute x={1} in x^2+{0}", "evaluate x^2+{0} at x={1}"]).format(a, a + 100)).replace(str(a + 100), str(rng.randint(2, 9))), f"simplify x^2+@0@"


def _sub_gen2(rng):
    c, xv = rng.randint(1, 9), rng.randint(2, 12)
    style = rng.randrange(3)
    if style == 0:
        return [str(xv), str(c)], f"put x={xv} into x^2+{c}", "sub x^2+@1@, x=@0@"
    if style == 1:
        return [str(xv), str(c)], f"substitute x={xv} in x^2+{c}", "sub x^2+@1@, x=@0@"
    return [str(c), str(xv)], f"evaluate x^2+{c} at x={xv}", "sub x^2+@0@, x=@1@"


T("sub", ["put x={1} into x^2+{0}"], _sub_gen2)


def _polydiv_gen(rng):
    a = rng.randint(2, 9)
    return [str(a ** 3), str(a)], _pick(rng, ["divide x^3-{0} by x-{1}", "polynomial division of x^3-{0} by x-{1}"]).format(a ** 3, a), "polydiv x^3-@0@, x-@1@"


T("polydiv", ["divide x^3-{0} by x-{1}"], _polydiv_gen)


def _partfrac_gen(rng):
    a = rng.randint(2, 9)
    return [str(a * a)], _pick(rng, ["partial fractions of 1/(x^2-{0})", "split 1/(x^2-{0}) into partial fractions"]).format(a * a), "partfrac 1/(x^2-@0@)"


T("partfrac", ["partial fractions of 1/(x^2-{0})"], _partfrac_gen)


# --- equations / calculus (expr templates) ---
def _solve_lin_gen(rng):
    a, b, xv = rng.randint(2, 12), rng.randint(1, 20), rng.randint(2, 15)
    return [str(a), str(b), str(a * xv + b)], _pick(rng, ["solve {0}x+{1}={2}", "find x: {0}x+{1}={2}", "solve for x in {0}x+{1}={2}"]).format(a, b, a * xv + b), "solve @0@x+@1@=@2@"


T("solve", ["solve {0}x+{1}={2}"], _solve_lin_gen)


def _solve_quad_gen(rng):
    a, b = rng.randint(2, 12), rng.randint(2, 12)
    return [str(a + b), str(a * b)], _pick(rng, ["solve x^2-{0}x+{1}=0", "roots of x^2-{0}x+{1}"]).format(a + b, a * b), "solve x^2-@0@x+@1@=0"


T("solve", ["solve x^2-{0}x+{1}=0"], _solve_quad_gen)


def _ineq_gen(rng):
    a = rng.randint(2, 15)
    return [str(a * a)], _pick(rng, ["solve x^2<{0}", "inequality x^2 < {0}"]).format(a * a), "ineq x^2<@0@"


T("ineq", ["solve x^2<{0}"], _ineq_gen)


def _system_gen(rng):
    x = rng.randint(5, 12); y = rng.randint(1, x - 1)
    return [str(x + y), str(x - y)], _pick(rng, ["solve x+y={0}, x-y={1}", "system: x+y={0} and x-y={1}"]).format(x + y, x - y), "system x+y=@0@, x-y=@1@"


T("system", ["solve x+y={0}, x-y={1}"], _system_gen)


def _nsolve_gen(rng):
    g = rng.choice([0, 1, 2])
    return [str(g)], _pick(rng, ["numerically solve cos(x)=x starting at {0}", "solve cos(x)=x approx from {0}"]).format(g), "nsolve cos(x)=x, x, @0@"


T("nsolve", ["numerically solve cos(x)=x starting at {0}"], _nsolve_gen)


def _diff_gen(rng):
    a = rng.randint(2, 9)
    return [str(a)], _pick(rng, ["differentiate x^{0}", "derivative of x^{0}", "d/dx x^{0}"]).format(a), "diff x^@0@"


T("diff", ["differentiate x^{0}"], _diff_gen)


def _integrate_gen(rng):
    a = rng.randint(1, 9)
    return [str(a)], _pick(rng, ["integrate x^{0}", "antiderivative of x^{0}"]).format(a), "integrate x^@0@"


T("integrate", ["integrate x^{0}"], _integrate_gen)


def _defint_gen(rng):
    a, b = rng.randint(1, 5), rng.randint(2, 6)
    return [str(a), str(b)], _pick(rng, ["integrate x^2 from {0} to {1}", "definite integral of x^2 between {0} and {1}"]).format(a, b), "integrate x^2, x, @0@, @1@"


T("integrate", ["integrate x^2 from {0} to {1}"], _defint_gen)


def _limit_gen(rng):
    a = rng.randint(2, 9)
    return [str(a)], _pick(rng, ["limit of sin({0}x)/x as x goes to 0", "limit sin({0}x)/x at 0"]).format(a), "limit sin(@0@x)/x, x, 0"


T("limit", ["limit of sin({0}x)/x as x goes to 0"], _limit_gen)


def _tangent_gen(rng):
    a = rng.randint(2, 9)
    return [str(a)], _pick(rng, ["tangent to x^2 at x={0}", "equation of tangent to y=x^2 at {0}"]).format(a), "tangent x^2, @0@"


T("tangent", ["tangent to x^2 at x={0}"], _tangent_gen)


def _extrema_gen(rng):
    a = rng.randint(1, 6)
    return [str(3 * a * a)], _pick(rng, ["find turning points of x^3-{0}x", "max and min of x^3-{0}x"]).format(3 * a * a), "extrema x^3-@0@x"


T("extrema", ["find turning points of x^3-{0}x"], _extrema_gen)


def _series_gen(rng):
    n = rng.randint(3, 6)
    return [str(n)], _pick(rng, ["series of exp(x) up to {0} terms", "Maclaurin series for exp(x), {0} terms"]).format(n), "series exp(x), x, 0, @0@"


T("series", ["series of exp(x) up to {0} terms"], _series_gen)


# --- trig / complex ---
def _todeg_gen(rng):
    d = rng.choice([30, 45, 60, 90])
    return [str(d)], _pick(rng, ["{0} degrees in radians please", "convert {0} degrees to radians"]).format(d), "torad @0@"


T("todeg", ["convert pi/{0} to degrees"], lambda rng: ([str(rng.choice([3, 4, 6]))],
    None, None))  # replaced below


def _todeg2_gen(rng):
    d = rng.choice([2, 3, 4, 6])
    return [str(d)], f"convert pi/{d} to degrees", "todeg pi/@0@"


TEMPLATES.pop()  # drop placeholder above
T("todeg", ["convert pi/{0} to degrees"], _todeg2_gen)
T("torad", ["{0} degrees in radians please"], _todeg_gen)
_simple("trigexpand", ["expand sin(2x) trig", "trig expand sin(2x)"], n=0) if False else None


def _trigexpand_gen(rng):
    a = rng.randint(2, 3)
    return [str(a)], _pick(rng, ["trig expand sin({0}x)", "expand sin({0}x) using trig identities"]).format(a), "trigexpand sin(@0@x)"


T("trigexpand", ["trig expand sin({0}x)"], _trigexpand_gen)


def _same_gen(rng):
    a = rng.randint(2, 4)
    return [str(a)], _pick(rng, ["are sin({0}x) and 2sin(x)cos(x) equal" if a == 2 else "check sin({0}x) equals 2sin(x)cos(x)"]).format(a), "same sin(@0@x), 2sin(x)cos(x)"


T("same", ["are sin(2x) and 2sin(x)cos(x) equal"], _same_gen)


def _polar_gen(rng):
    a, b = rng.randint(1, 9), rng.randint(1, 9)
    return [str(a), str(b)], _pick(rng, ["polar form of {0}+{1}i", "convert {0}+{1}i to polar"]).format(a, b), "polar @0@+@1@i"


T("polar", ["polar form of {0}+{1}i"], _polar_gen)


def _triangle_gen(rng):
    triples = [(3, 4, 5), (5, 12, 13), (6, 8, 10), (8, 15, 17), (7, 24, 25), (9, 12, 15), (20, 21, 29), (12, 16, 20)]
    a, b, c = triples[rng.randrange(len(triples))]
    return [str(a), str(b), str(c)], _pick(rng, ["triangle with sides {0}, {1}, {2} angles please", "find angles of triangle a={0} b={1} c={2}"]).format(a, b, c), "triangle a=@0@, b=@1@, c=@2@"


T("triangle", ["triangle with sides {0}, {1}, {2}"], _triangle_gen)


# --- vector calculus / ode / sums / transforms ---
def _grad_gen(rng):
    a = rng.randint(2, 9)
    return [str(a)], _pick(rng, ["gradient of x^{0}*y+z", "grad of x^{0}y+z"]).format(a), "grad x^@0@*y+z"


T("grad", ["gradient of x^{0}*y"], _grad_gen)


def _div_gen(rng):
    a = rng.randint(1, 5)
    return [str(a)], _pick(rng, ["divergence of [x*y, y, z*{0}]", "div of [xy, y, {0}z]"]).format(a), "divergence [x*y, y, @0@*z]"


T("divergence", ["divergence of [x*y, y, z*{0}]"], _div_gen)


def _curl_gen(rng):
    a = rng.randint(1, 6)
    return [str(a)], _pick(rng, ["curl of [-{0}*y, x, 0]", "curl of [-y*{0}, x, 0]"]).format(a), "curl [-@0@*y, x, 0]"


T("curl", ["curl of [-{0}*y, x, 0]"], _curl_gen)


def _dbl_gen(rng):
    a, b = rng.randint(1, 3), rng.randint(1, 3)
    return [str(a), str(b)], _pick(rng, ["double integral of x*y, x 0 to {0}, y 0 to {1}"]).format(a, b), "dblintegrate x*y, x, 0, @0@, y, 0, @1@"


T("dblintegrate", ["double integral of x*y, x 0 to {0}, y 0 to {1}"], _dbl_gen)


def _ode_gen(rng):
    k = rng.randint(1, 4)
    return [str(k)], _pick(rng, ["solve y'={0}y", "ode y' = {0} y"]).format(k), "ode y'=@0@y"


T("ode", ["solve y'={0}y"], _ode_gen)


def _ode2_gen(rng):
    a = rng.randint(1, 5)
    return [str(a)], _pick(rng, ["solve y''+y=0 with y(0)={0}", "harmonic oscillator y''+y=0, y(0)={0}"]).format(a), "ode y''+y=0, y(0)=@0@"


T("ode", ["solve y''+y=0"], _ode2_gen)


def _sum_gen(rng):
    n = rng.randint(10, 200)
    return [str(n)], _pick(rng, ["sum of k from 1 to {0}", "add up k=1 to {0}"]).format(n), "sum k, k, 1, @0@"


T("sum", ["sum of k from 1 to {0}"], _sum_gen)


def _prod_gen(rng):
    n = rng.randint(3, 10)
    return [str(n)], _pick(rng, ["product of k from 1 to {0}", "multiply k from 1 to {0}"]).format(n), "product k, k, 1, @0@"


T("product", ["product of k from 1 to {0}"], _prod_gen)


_simple("aterm", ["next term: first {0} step {1} position {2}", "arithmetic term first {0} difference {1} at position {2}"], n=3, lo=1, hi=20)
_simple("gterm", ["geometric term first {0} ratio {1} position {2}", "gterm first {0} ratio {1} position {2}"], n=3, lo=1, hi=10)


def _laplace_gen(rng):
    n = rng.randint(1, 4)
    return [str(n)], _pick(rng, ["laplace transform of t^{0}", "Laplace of t^{0}"]).format(n), "laplace t^@0@"


T("laplace", ["laplace transform of t^{0}"], _laplace_gen)


def _invlaplace_gen(rng):
    a = rng.randint(1, 6)
    return [str(a)], _pick(rng, ["inverse laplace of 1/(s-{0})", "inverse Laplace transform of 1/(s-{0})"]).format(a), "invlaplace 1/(s-@0@)"


T("invlaplace", ["inverse laplace of 1/(s-{0})"], _invlaplace_gen)


T("fourier", ["fourier transform of exp(-x^2)", "Fourier transform of exp(-x^2)"], lambda rng: ([], "fourier transform of exp(-x^2)", "fourier exp(-x^2)"))


# --- matrices / vectors ---
def _matrix_pair(rng):
    v = [rng.randint(0, 9) for _ in range(8)]
    req = f"{{0}} and {{1}}"
    return v


def _matgen(cmd):
    def gen(rng):
        a = [[rng.randint(0, 9) for _ in range(2)] for _ in range(2)]
        b = [[rng.randint(0, 9) for _ in range(2)] for _ in range(2)]

        def ms(m): return "[[" + "],[".join(",".join(str(x) for x in row) for row in m) + "]]"
        def mt(m): return "[[" + "],[".join(",".join(f"@{i}@" for i in range(r * 2, r * 2 + 2)) for r in range(2)) + "]]"
        flat = [str(x) for row in a for x in row] + [str(x) for row in b for x in row]
        opw = {"madd": "add", "mmul": "multiply"}[cmd]
        req = _pick(rng, [f"{opw} matrices {ms(a)} and {ms(b)}", f"{cmd.replace('madd','add').replace('mmul','multiply')} {ms(a)} {ms(b)}"])
        return flat, req, f"{cmd} {mt(a)}, {mt(b)}"
    return gen


T("madd", ["add matrices {0}"], _matgen("madd"))
T("mmul", ["multiply matrices {0}"], _matgen("mmul"))


def _mat1(cmd, phrase):
    def gen(rng):
        a = [[rng.randint(0, 9) for _ in range(2)] for _ in range(2)]
        if cmd in ("det", "inv") and a[0][0] * a[1][1] - a[0][1] * a[1][0] == 0:
            a[1][1] += 1
        def ms(m): return "[[" + "],[".join(",".join(str(x) for x in row) for row in m) + "]]"
        flat = [str(x) for row in a for x in row]
        tmpl = "[[" + "],[".join(",".join(f"@{i}@" for i in range(r * 2, r * 2 + 2)) for r in range(2)) + "]]"
        return flat, phrase.format(ms(a)), f"{cmd} {tmpl}"
    return gen


T("transpose", ["transpose {0}"], _mat1("transpose", "transpose {0}"))
T("det", ["determinant of {0}"], _mat1("det", "determinant of {0}"))
T("inv", ["inverse of matrix {0}"], _mat1("inv", "inverse of matrix {0}"))
T("rank", ["rank of {0}"], _mat1("rank", "rank of {0}"))
T("rref", ["row reduce {0}"], _mat1("rref", "row reduce {0}"))
T("eigen", ["eigenvalues of {0}"], _mat1("eigen", "eigenvalues of {0}"))


def _vecgen(cmd):
    def gen(rng):
        v = [rng.randint(0, 9) for _ in range(3)]
        w = [rng.randint(0, 9) for _ in range(3)]
        vs = "[" + ",".join(map(str, v)) + "]"
        ws = "[" + ",".join(map(str, w)) + "]"
        vt = "[" + ",".join(f"@{i}@" for i in range(3)) + "]"
        wt = "[" + ",".join(f"@{i+3}@" for i in range(3)) + "]"
        words = {"dot": "dot product of", "cross": "cross product of", "angle": "angle between"}
        if cmd == "angle" and (not any(v) or not any(w)):
            v[0] = w[0] = 1
            vs = "[" + ",".join(map(str, v)) + "]"; ws = "[" + ",".join(map(str, w)) + "]"
        if cmd == "norm":
            return [str(x) for x in v], f"length of vector {vs}", f"norm {vt}"
        return [str(x) for x in v + w], f"{words[cmd]} {vs} and {ws}", f"{cmd} {vt}, {wt}"
    return gen


T("dot", ["dot product of {0}"], _vecgen("dot"))
T("cross", ["cross product of {0}"], _vecgen("cross"))
T("norm", ["length of vector {0}"], _vecgen("norm"))
T("angle", ["angle between {0}"], _vecgen("angle"))


# --- shapes / geometry / stats / prob / misc ---
def _area_circle_gen(rng):
    a = rng.randint(2, 20)
    return [str(a)], _pick(rng, ["area of circle radius {0}", "area circle {0}"]).format(a), "area circle, @0@"


T("area", ["area of circle radius {0}"], _area_circle_gen)


def _vol_sphere_gen(rng):
    a = rng.randint(2, 20)
    return [str(a)], _pick(rng, ["volume of sphere radius {0}", "volume sphere {0}"]).format(a), "volume sphere, @0@"


T("volume", ["volume of sphere radius {0}"], _vol_sphere_gen)


def _area_rect_gen(rng):
    a, b = rng.randint(2, 20), rng.randint(2, 20)
    return [str(a), str(b)], _pick(rng, ["area of rectangle {0} by {1}", "rectangle area {0} x {1}"]).format(a, b), "area rectangle, @0@, @1@"


T("area", ["area of rectangle {0} by {1}"], _area_rect_gen)


def _vol_cyl_gen(rng):
    a, b = rng.randint(1, 9), rng.randint(1, 9)
    return [str(a), str(b)], _pick(rng, ["volume of cylinder radius {0} height {1}"]).format(a, b), "volume cylinder, @0@, @1@"


T("volume", ["volume of cylinder radius {0} height {1}"], _vol_cyl_gen)


def _dist_gen(rng):
    a, b = rng.randint(1, 9), rng.randint(1, 9)
    return [str(a), str(b)], _pick(rng, ["distance from (0,0) to ({0},{1})", "distance between (0,0) and ({0},{1})"]).format(a, b), "distance (0,0), (@0@,@1@)"


T("distance", ["distance from (0,0) to ({0},{1})"], _dist_gen)


def _mid_gen(rng):
    a, b = rng.randint(2, 20), rng.randint(2, 20)
    return [str(a), str(b)], _pick(rng, ["midpoint of (0,0) and ({0},{1})"]).format(a, b), "midpoint (0,0), (@0@,@1@)"


T("midpoint", ["midpoint of (0,0) and ({0},{1})"], _mid_gen)


def _line_gen(rng):
    m, b = rng.randint(1, 9), rng.randint(1, 9)
    nums = ["0", str(b), "1", str(m + b)]
    return nums, f"line through (0,{b}) and (1,{m+b})", "line (@0@,@1@), (@2@,@3@)"


T("line", ["line through (0,{1}) and (1,{2})"], _line_gen)


def _cross_gen(rng):
    a = rng.randint(1, 9)
    return [str(2 * a)], _pick(rng, ["where do y=x and y={0}-x cross", "intersection of y=x and y={0}-x"]).format(2 * a), "crosspoint y=x, y=@0@-x"


T("crosspoint", ["where do y=x and y={0}-x cross"], _cross_gen)


def _stats_gen(cmd):
    def gen(rng):
        vals = [rng.randint(1, 20) for _ in range(5)]
        phrase = {"mean": "mean of", "median": "median of", "mode": "mode of",
                  "pstdev": "population standard deviation of", "stdev": "sample standard deviation of"}[cmd]
        return [str(v) for v in vals], f"{phrase} " + ", ".join(map(str, vals)), f"{cmd} " + ", ".join(f"@{i}@" for i in range(5))
    return gen


for _c in ("mean", "median", "mode", "pstdev", "stdev"):
    T(_c, ["mean of {0}"], _stats_gen(_c))


def _regress_gen(rng):
    m = rng.randint(1, 5)
    pts = [(i, m * i + 1) for i in range(3)]
    nums = [str(x) for p in pts for x in p]
    req = "regression line through " + ", ".join(f"({x},{y})" for x, y in pts)
    tmpl = "regress " + ", ".join(f"(@{2*i}@,@ {2*i+1}@)" if False else f"(@{2*i}@,@{2*i+1}@)" for i in range(3))
    return nums, req, tmpl


T("regress", ["regression line through {0}"], _regress_gen)


def _comb_gen(cmd):
    def gen(rng):
        n = rng.randint(5, 30); r = rng.randint(1, n)
        word = "combinations" if cmd == "ncr" else "permutations"
        req = _pick(rng, [f"{n} choose {r}" if cmd == "ncr" else f"{n} permute {r}",
                          f"{word} {n} taken {r}", f"{cmd} {n} {r}"])
        return [str(n), str(r)], req, f"{cmd} @0@, @1@"
    return gen


T("ncr", ["{0} choose {1}"], _comb_gen("ncr"))
T("npr", ["{0} permute {1}"], _comb_gen("npr"))


def _binom_gen(rng):
    n = rng.randint(3, 20); k = min(rng.randint(1, 5), n); p1 = rng.randint(1, 9)
    nums = [str(n), str(k), f"0.{p1}"]
    req = _pick(rng, ["binomial probability {0} trials {1} wins p=0.{2}", "binom {0} {1} probability 0.{2}"]).format(n, k, p1)
    return nums, req, "binom @0@, @1@, @2@"


T("binom", ["binomial probability {0} trials {1} wins p=0.{2}"], _binom_gen)


def _poisson_gen(rng):
    k, lam = rng.randint(0, 6), rng.randint(1, 6)
    return [str(k), str(lam)], _pick(rng, ["poisson probability {0} events average {1}", "P(X={0}) poisson mean {1}"]).format(k, lam), "poisson @0@, @1@"


T("poisson", ["poisson probability {0} events average {1}"], _poisson_gen)


def _normal_gen(rng):
    v = rng.choice([0, 1, 2])
    return [str(v)], _pick(rng, ["normal cdf at {0} standard", "P(Z<={0}) normal"]).format(v), "normalcdf @0@, 0, 1"


T("normalcdf", ["normal cdf at {0} standard"], _normal_gen)


def _entropy_gen(rng):
    p1, p2 = rng.choice([(50, 50), (25, 75), (30, 70), (10, 90), (40, 60)])
    nums = [f"0.{p1}", f"0.{p2}"]
    req = _pick(rng, ["entropy of probabilities 0.{0} and 0.{1}", "shannon entropy 0.{0}, 0.{1}"]).format(p1, p2)
    return nums, req, "entropy @0@, @1@"


T("entropy", ["entropy of probabilities 0.{0} and 0.{1}"], _entropy_gen)


def _min_gen(rng):
    a = rng.randint(2, 9)
    return [str(a)], _pick(rng, ["minimum of (x-{0})^2+1", "minimise (x-{0})^2+1"]).format(a), "minimize (x-@0@)^2+1"


T("minimize", ["minimum of (x-{0})^2+1"], _min_gen)


def _maxlp_gen(rng):
    b = rng.randint(2, 6)
    return [str(b)], _pick(rng, ["maximise 3x+2y subject to x+y<={0}".replace("{0}", str(b))]).format(), "maximize 3x+2y, x+y<=@0@, x<=@0@, x>=0, y>=0"


T("maximize", ["maximise 3x+2y with x+y<={0}"], _maxlp_gen)


def _nint_gen(rng):
    a, b = rng.randint(0, 1), rng.randint(1, 2)
    return [str(a), str(b)], _pick(rng, ["numerically integrate exp(-x^2) from {0} to {1}"]).format(a, b), "nintegrate exp(-x^2), x, @0@, @1@"


T("nintegrate", ["numerically integrate exp(-x^2) from {0} to {1}"], _nint_gen)


def _logic_gen(rng):
    req = _pick(rng, ["simplify logic (A and B) or (A and not B)", "boolean simplify (A and B) or (A and not B)", "logic: A or not A"])
    cmd = "logic A or not A" if req.endswith("A or not A") else "logic (A and B) or (A and not B)"
    return [], req, cmd


T("logic", ["simplify logic (A and B) or (A and not B)"], _logic_gen)
T("truthtable", ["truth table for A and B"], lambda rng: ([], "truth table for A and B", "truthtable A and B"))


def _set_gen(cmd):
    def gen(rng):
        a, b, c = rng.sample(range(1, 12), 3)
        word = "union" if cmd == "union" else "intersection"
        req = _pick(rng, [f"{word} of {{{a},{b}}} and {{{b},{c}}}", f"{cmd} {{{a},{b}}} {{{b},{c}}}"])
        return [str(a), str(b), str(c)], req, f"{cmd} {{@0@,@1@}}, {{@1@,@2@}}"
    return gen


T("union", ["union of {0}"], _set_gen("union"))
T("intersection", ["intersection of {0}"], _set_gen("intersection"))


def _shortest_gen(rng):
    a, b, c = rng.randint(2, 9), rng.randint(1, 4), rng.randint(1, 4)
    return [str(a), str(b), str(c)], _pick(rng, ["shortest path A to B edges A-B:{0}, A-C:{1}, C-B:{2}".format(a, b, c)]).format(), "shortest [A-B:@0@, A-C:@1@, C-B:@2@], A, B"


T("shortest", ["shortest path A to B edges {0}"], _shortest_gen)


def _convert_gen(rng):
    v = rng.randint(1, 50)
    return [str(v)], _pick(rng, ["convert {0} km to miles", "{0} kilometres in miles"]).format(v), "convert @0@, km, mile"


T("convert", ["convert {0} km to miles"], _convert_gen)


def _days_gen(rng):
    d = rng.randint(2, 28)
    nums = ["2026", "01", "01", "2026", "01", f"{d:02d}"]
    req = f"days between 2026-01-01 and 2026-01-{d:02d}"
    return nums, req, "days @0@-@1@-@2@, @3@-@4@-@5@"


T("days", ["days between 2026-01-01 and 2026-01-{0}"], _days_gen)


_simple("simple", ["simple interest on {0} at {1} percent for {2} years", "simple interest {0} {1}% {2} years"], n=3, lo=2, hi=5000)
def _compound_gen(rng):
    p, r, t = rng.randint(100, 100000), rng.randint(1, 30), rng.randint(1, 20)
    return [str(p), str(r), str(t)], _pick(rng, ["compound total {0} at {1} percent for {2} years", "compound interest total {0} {1}% {2}y"]).format(p, r, t), "compound @0@, @1@, @2@"


T("compound", ["compound total {0} at {1} percent for {2} years"], _compound_gen)
_simple("emi", ["monthly emi for loan {0} at {1} percent over {2} months", "emi {0} {1}% {2} months"], n=3, lo=2, hi=100000)


def _plot_gen(rng):
    a = rng.randint(2, 5)
    return [str(a)], _pick(rng, ["draw graph of x^{0}", "plot x^{0} from -5 to 5"]).format(a), "plot x^@0@, x, -5, 5"


T("plot", ["draw graph of x^{0}"], _plot_gen)


# --- unsupported / ask (about 10%) ---
_CHAT = ["prove that there are infinitely many primes", "tell me a story about a cat",
         "write a poem about the moon", "what is the meaning of life", "who won the football last night",
         "explain quantum gravity in detail please", "is {0} a lucky number overall", "hello there friend",
         "thank you so much for your help", "goodbye and good luck"]
_ASK = ["what is {0}% of", "add them together", "what is the answer", "calculate the area",
        "solve for the unknown", "find x please"]


def _noise(rng, text):
    r = rng.random()
    if r < 0.05 and len(text) > 3:
        text = text[0].upper() + text[1:]
    elif r < 0.10:
        text = text.replace("*", rng.choice(["×", "x", "*"]))
    elif r < 0.13:
        words = text.split(" ")
        for i, w in enumerate(words):
            if len(w) > 4 and w.isalpha():
                j = rng.randrange(len(w) - 1)
                words[i] = w[:j] + w[j + 1] + w[j] + w[j + 2:]
                break
        text = " ".join(words)
    return text


def _resolve(cmd_tmpl, nums, found, tid, req):
    """Map @i@ -> the N-token of the i-th intended value inside the request.
    Template literals (x^2, =0, (0,0)) also get hidden, so match nums as a subsequence."""
    pos, start = [], 0
    for v in nums:
        hit = next((j for j in range(start, len(found)) if found[j] == str(v)), None)
        if hit is None:
            raise RuntimeError(f"slot mismatch for {tid}: nums={nums} found={found} req={req!r}")
        pos.append(hit); start = hit + 1
    command = cmd_tmpl
    for i, p in enumerate(pos):
        command = command.replace(f"@{i}@", f"N{p + 1}")
    return command


# First template of every command ALWAYS trains (never val): many commands have a
# single template, and holding it out would leave that command completely untrained.
def _first_templates():
    first = {}
    for tid_, cmd_, _, _ph in TEMPLATES:
        first.setdefault(cmd_, tid_)
    return first


_FIRST_TEMPLATE = _first_templates()


def _is_val_template(tid, cmd):
    if tid == _FIRST_TEMPLATE[cmd]:
        return False
    return int(hashlib.md5(tid.encode()).hexdigest(), 16) % 10 == 0  # stable across runs (unlike hash())


def _sample_is_val(text, numbers=()):
    """10% of always-train templates still contribute val samples (new numbers, known wording).
    Numbers are included: hidden texts alone have too few distinct values to hash evenly."""
    key = text + "|" + ",".join(numbers)
    return int(hashlib.md5(key.encode()).hexdigest(), 16) % 10 == 0


def make_sample(rng):
    roll = rng.random()
    if roll < 0.07:  # unsupported chat/proof/story
        req = _pick(rng, _CHAT)
        if "{0}" in req:
            req = req.format(rng.randint(2, 99))
        hidden, nums = hide(_noise(rng, req))
        return {"request": hidden, "command": "unsupported", "numbers": nums,
                "cmd": "unsupported", "template": "chat"}, int(_sample_is_val(hidden + "unsupported", nums))
    if roll < 0.10:  # missing information -> ask
        req = _pick(rng, _ASK).format(rng.randint(2, 99)) if "{0}" in _pick(rng, _ASK) else _pick(rng, _ASK)
        hidden, nums = hide(req)
        return {"request": hidden, "command": "ask", "numbers": nums, "cmd": "ask", "template": "ask"}, int(_sample_is_val(hidden + "ask", nums))
    cmds = sorted({t[1] for t in TEMPLATES})
    cmd = cmds[rng.randrange(len(cmds))]
    pool = [t for t in TEMPLATES if t[1] == cmd]
    tid, _, phrases, gen = pool[rng.randrange(len(pool))]
    nums, req, cmd_tmpl = gen(rng)
    req = _noise(rng, req)
    hidden, found = hide(req)
    command = _resolve(cmd_tmpl, nums, found, tid, req)
    if re.search(r"@\d+@", command):
        raise RuntimeError(f"unfilled slot {tid}: {command}")
    val = 1 if (_is_val_template(tid, cmd) or _sample_is_val(hidden + command, found)) else 0
    return {"request": hidden, "command": command, "numbers": found, "cmd": cmd, "template": tid}, val


def generate(n=100_000, seed=42):
    rng = random.Random(seed)
    train, val = [], []
    for _ in range(n):
        s, is_val = make_sample(rng)
        (val if is_val == 1 else train).append(s)
    return train, val


HUMAN_PHRASES = {
    "percent": "how much is {0} percent of {1} roughly",
    "calc": "work out {0}",
    "simplify": "can you simplify {0}",
    "solve": "find x if {0}",
}


def generate_human(seed=7):
    """Step 3 seed set: 3 per command with held-out phrasings (lock; never train on)."""
    rng = random.Random(seed)
    out = []
    by_cmd = {}
    for tid, cmd, phrases, gen in TEMPLATES:
        by_cmd.setdefault(cmd, gen)
    prefixes = ["quick question: ", "please help with this one - ", "hi, can you do this? ", ""]
    for cmd in sorted(by_cmd):
        for i in range(3):
            nums, req, cmd_tmpl = by_cmd[cmd](rng)
            req = prefixes[i % len(prefixes)] + req  # held-out wording; numbers kept intact
            hidden, found = hide(req)
            command = _resolve(cmd_tmpl, nums, found, cmd, req)
            out.append({"request": hidden, "command": command, "numbers": found, "cmd": cmd})
    return out


def validate_sample(s):
    cmd = s["command"]
    word = cmd.split(" ")[0]
    if word not in COMMANDS:
        return False
    if cmd.count("(") != cmd.count(")") or cmd.count("[") != cmd.count("]"):
        return False
    for m in re.finditer(r"N(\d{1,2})\b", cmd):
        if int(m.group(1)) > len(s["numbers"]):
            return False
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description="PicoMath data maker (plan Step 4)")
    ap.add_argument("--n", type=int, default=100_000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--check", type=int, default=500, help="samples to run through the calculator")
    args = ap.parse_args(argv)
    train, val = generate(args.n, args.seed)
    bad = [s for s in train + val if not validate_sample(s)]
    if bad:
        print(f"WARNING: {len(bad)} invalid samples dropped, e.g. {bad[0]}")
        train = [s for s in train if validate_sample(s)]
        val = [s for s in val if validate_sample(s)]
    data = ROOT / "data"
    data.mkdir(parents=True, exist_ok=True)
    for name, rows in (("train", train), ("val", val), ("human_test", generate_human())):
        with open(data / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for s in rows:
                f.write(json.dumps(s) + "\n")
        print(f"{name}: {len(rows)} -> {data / name}.jsonl")
    if args.check:
        from .calculator import run_command
        rng = random.Random(1)
        sample = rng.sample(train, min(args.check, len(train)))
        fails = 0
        for s in sample:
            try:
                run_command(restore(s["command"], s["numbers"]))
            except Exception as ex:
                fails += 1
                if fails <= 5:
                    print("CHECK FAIL", s["command"], "->", restore(s["command"], s["numbers"]), type(ex).__name__, ex)
        print(f"calculator check: {len(sample) - fails}/{len(sample)} commands run clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
