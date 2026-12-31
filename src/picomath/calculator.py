"""Fixed-command calculator (plan §2) + plain-math reader (§1.1). No model.

Every handler returns the answer string only; formatting here follows the
tables in PicoMath_calculator_plan.md. All solving runs in a worker
subprocess (see service.py) with a size/time budget.
"""
import math
import re
from datetime import date

import sympy as sp

from .expr import (CalcError, FUNCS, fmt, fmt_with_approx, excluded_values,
                   find_relation, parse_expr, parse_with_parser, split_top, symbol)

COMMANDS = [
    "calc", "root", "percent", "change", "divmod", "round", "digits",
    "isprime", "factorint", "divisors", "gcd", "lcm", "nextprime", "powmod",
    "modinv", "base", "factorial", "fib",
    "simplify", "expand", "factor", "partfrac", "sub", "polydiv",
    "solve", "system", "ineq", "nsolve",
    "todeg", "torad", "trigexpand", "same", "triangle", "polar",
    "diff", "integrate", "limit", "series", "tangent", "extrema",
    "grad", "divergence", "curl", "dblintegrate", "ode",
    "sum", "product", "aterm", "gterm",
    "laplace", "invlaplace", "fourier",
    "madd", "mmul", "transpose", "det", "inv", "rank", "rref", "eigen",
    "dot", "cross", "norm", "angle",
    "area", "volume", "distance", "midpoint", "line", "crosspoint",
    "mean", "median", "mode", "pstdev", "stdev", "regress",
    "ncr", "npr", "binom", "poisson", "normalcdf",
    "minimize", "maximize", "nintegrate",
    "logic", "truthtable", "union", "intersection", "shortest",
    "convert", "days", "simple", "compound", "emi", "entropy", "plot",
    "help", "ask", "unsupported",
]

MAX_INT = 10**12


# ---------------------------------------------------------------- helpers
def _args(rest, expect=None):
    parts = split_top(rest) if rest.strip() else []
    if expect and len(parts) == 1 and " " in parts[0]:
        ws = parts[0].split()
        if len(ws) >= expect:
            parts = ws
    return parts


def _need(args, n, cmd):
    if len(args) < n:
        raise CalcError(f"{cmd} needs {n} input(s), separated by commas")


def _num(text):
    e = parse_expr(text)
    if e.free_symbols or not e.is_number:
        raise CalcError(f"expected a number, got {text!r}")
    return sp.simplify(e) if not isinstance(e, sp.Float) else e


def _int(text, cmd="input"):
    e = _num(text)
    if not e.is_Integer:
        raise CalcError(f"{cmd} must be a whole number")
    if abs(int(e)) > MAX_INT:
        raise CalcError("number too large (blocked)")
    return int(e)


def _var_of(*exprs, explicit=None):
    if explicit:
        return symbol(explicit) if isinstance(explicit, str) else explicit
    syms = set()
    for e in exprs:
        syms |= e.free_symbols
    syms = {s for s in syms if s != sp.I}
    if sp.Symbol("x") in syms or not syms:
        return sp.Symbol("x")
    if len(syms) == 1:
        return next(iter(syms))
    return None  # unclear -> caller asks


def _eq(text):
    r = find_relation(text)
    if not r or r[1] not in ("=", "=="):
        raise CalcError(f"expected an equation with =, got {text!r}")
    return parse_expr(r[0]) - parse_expr(r[2])


def _is(var, explicit):
    return symbol(explicit) if explicit else _var_of(var)


def _check_roots(eq, var, sols):
    """Plan Step 1: put roots back into the equation; drop failures."""
    good = []
    for s in sols:
        try:
            r = sp.N(eq.subs(var, s))
            if abs(complex(r)) < 1e-8 or sp.simplify(eq.subs(var, s)) == 0:
                good.append(s)
        except Exception:
            if sp.simplify(eq.subs(var, s)) == 0:
                good.append(s)
    return good


def _fmt_sols(sols, var):
    return ", ".join(f"{var.name} = {fmt(s)}" if len(sols) > 1 and False else fmt(s) for s in sols)


def _parse_matrix(text):
    text = text.strip()
    if not (text.startswith("[[") and text.endswith("]]")):
        raise CalcError(f"expected a matrix like [[1,2],[3,4]], got {text!r}")
    rows = []
    for row in split_top(text[1:-1]):
        row = row.strip()
        if not (row.startswith("[") and row.endswith("]")):
            raise CalcError("matrix rows must be [..]")
        rows.append([parse_expr(c) for c in split_top(row[1:-1])])
    if not rows or any(len(r) != len(rows[0]) for r in rows):
        raise CalcError("matrix rows must all have the same length")
    return sp.Matrix(rows)


def _parse_vector(text):
    text = text.strip()
    if not (text.startswith("[") and text.endswith("]")) or text.startswith("[["):
        raise CalcError(f"expected a vector like [1,2,3], got {text!r}")
    return [parse_expr(c) for c in split_top(text[1:-1])]


def _parse_point(text):
    text = text.strip()
    if not (text.startswith("(") and text.endswith(")")):
        parts = _parse_vector(text)
        if len(parts) != 2:
            raise CalcError(f"expected a point like (1,2), got {text!r}")
        return parts
    parts = [parse_expr(c) for c in split_top(text[1:-1])]
    if len(parts) != 2:
        raise CalcError(f"expected a point like (1,2), got {text!r}")
    return parts


def _simp(e):
    try:
        return sp.simplify(e)
    except Exception:
        return e


def _eval_num(e):
    """Evaluate a closed-form expr exactly where possible, else float."""
    try:
        v = sp.simplify(e)
        return v
    except Exception:
        return e


# ---------------------------------------------------------------- arithmetic / number theory
def _calc(rest):
    return fmt_with_approx(_eval_num(parse_expr(rest)))


def _digits(rest):
    a = _args(rest, 2); _need(a, 2, "digits")
    e = _num(a[0]); n = _int(a[1], "digits count")
    if n < 0 or n > 5000:
        raise CalcError("digits count must be between 0 and 5000")
    from decimal import Decimal, getcontext
    getcontext().prec = n + 10
    v = Decimal(str(sp.N(e, n + 10)))
    s = f"{v:.{n}f}"
    return s


def _factorint_str(n):
    f = sp.factorint(n)
    if n < 0:
        return "-" + _factorint_str(-n)
    parts = []
    for p in sorted(f):
        parts.append(f"{p}^{f[p]}" if f[p] > 1 else f"{p}")
    return " × ".join(parts) if parts else "1"


def _h_arith(cmd, rest):
    a = _args(rest, 2)
    if cmd == "root":
        _need(a, 1, cmd); v = _num(a[0])
        n = _num(a[1]) if len(a) > 1 else 2
        if n == 0: raise CalcError("root index cannot be 0")
        return fmt_with_approx(_simp(v ** (1 / n)) if not (v.is_Integer and v.is_nonnegative) else _simp(sp.root(v, n)))
    if cmd == "percent":
        _need(a, 2, cmd); return fmt_with_approx(_num(a[0]) / 100 * _num(a[1]))
    if cmd == "change":
        _need(a, 2, cmd); old, new = _num(a[0]), _num(a[1])
        if old == 0: raise CalcError("change from 0 is not defined")
        pct = (new - old) / old * 100
        kind = "increase" if new >= old else "decrease"
        return f"{fmt_with_approx(_simp(pct))}% {kind}"
    if cmd == "divmod":
        _need(a, 2, cmd); x, y = _int(a[0]), _int(a[1])
        if y == 0: raise CalcError("cannot divide by 0")
        q, r = divmod(x, y); return f"{q} remainder {r}"
    if cmd == "round":
        _need(a, 2, cmd); v, n = _num(a[0]), _int(a[1])
        if abs(n) > 12: raise CalcError("round places too large")
        out = round(float(v), n)
        s = f"{out:.{max(n,0)}f}" if n > 0 else str(int(out))
        return s.rstrip("0").rstrip(".") if n > 0 else s
    if cmd == "digits":
        return _digits(rest)
    raise CalcError(f"unknown command {cmd}")


def _h_numtheory(cmd, rest):
    a = _args(rest, 3)
    if cmd == "isprime":
        _need(a, 1, cmd); return "yes" if sp.isprime(_int(a[0])) else "no"
    if cmd == "factorint":
        _need(a, 1, cmd); n = _int(a[0])
        if n == 0: raise CalcError("0 has no prime factors")
        return _factorint_str(n)
    if cmd == "divisors":
        _need(a, 1, cmd); n = abs(_int(a[0]))
        if n == 0: raise CalcError("0 has infinitely many divisors")
        return ", ".join(str(d) for d in sp.divisors(n))
    if cmd in ("gcd", "lcm"):
        _need(a, 2, cmd); vals = [_int(x) for x in a]
        return str(math.gcd(*vals) if cmd == "gcd" else math.lcm(*vals))
    if cmd == "nextprime":
        _need(a, 1, cmd); return str(sp.nextprime(_int(a[0])))
    if cmd == "powmod":
        _need(a, 3, cmd); b, e, m = (_int(x) for x in a[:3])
        if m <= 0: raise CalcError("modulus must be positive")
        if e < 0: raise CalcError("exponent must not be negative")
        return str(pow(b, e, m))
    if cmd == "modinv":
        _need(a, 2, cmd); x, m = _int(a[0]), _int(a[1])
        if m <= 0: raise CalcError("modulus must be positive")
        try: return str(pow(x, -1, m))
        except ValueError: raise CalcError("no inverse exists")
    if cmd == "base":
        _need(a, 2, cmd); n, b = _int(a[0]), _int(a[1])
        if not 2 <= b <= 36: raise CalcError("base must be between 2 and 36")
        return sp.ntheory.residue_ntheory.discrete_log if False else _to_base(n, b)
    if cmd == "factorial":
        _need(a, 1, cmd); n = _int(a[0])
        if n < 0: raise CalcError("factorial needs a non-negative whole number")
        if n > 5000: raise CalcError("factorial too large (blocked)")
        return str(math.factorial(n))
    if cmd == "fib":
        _need(a, 1, cmd); n = _int(a[0])
        if n < 0 or n > 100000: raise CalcError("fib index out of range (blocked)")
        return str(int(sp.fibonacci(n)))
    raise CalcError(f"unknown command {cmd}")


def _to_base(n, b):
    if n == 0: return "0"
    digs = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    sign = "-" if n < 0 else ""; n = abs(n); out = ""
    while n:
        out = digs[n % b] + out; n //= b
    return sign + out


# ---------------------------------------------------------------- algebra
def _h_algebra(cmd, rest):
    a = _args(rest, 2)
    if cmd == "simplify":
        e = parse_expr(rest)
        out = _simp(sp.cancel(e)) if e.free_symbols else _simp(e)
        if e.has(sp.sin, sp.cos, sp.tan):
            out = sp.trigsimp(out)
        return fmt(out) + excluded_values(e)
    if cmd == "expand":
        return fmt(sp.expand(parse_expr(rest)))
    if cmd == "factor":
        return fmt(sp.factor(parse_expr(rest)))
    if cmd == "partfrac":
        return fmt(sp.apart(parse_expr(rest)))  # no _simp: it would recombine the pieces
    if cmd == "sub":
        _need(a, 2, cmd)
        e = parse_expr(a[0]); subs = {}
        for part in a[1:]:
            r = find_relation(part)
            if not r or r[1] not in ("=", "=="):
                raise CalcError(f"expected x=3 style input, got {part!r}")
            subs[parse_expr(r[0])] = parse_expr(r[2])
        return fmt_with_approx(_simp(e.subs(subs)))
    if cmd == "polydiv":
        _need(a, 2, cmd); p, d = parse_expr(a[0]), parse_expr(a[1])
        var = _var_of(p, d)
        if var is None: raise CalcError("which letter? polydiv needs one main letter")
        q, r = sp.div(sp.Poly(p, var), sp.Poly(d, var)) if p.is_polynomial(var) and d.is_polynomial(var) \
            else (sp.cancel(p / d), sp.Integer(0))
        return f"{fmt(q.as_expr())}, remainder {fmt(r.as_expr())}"
    raise CalcError(f"unknown command {cmd}")


# ---------------------------------------------------------------- equations
_OPS = {"<": sp.StrictLessThan, "<=": sp.LessThan, ">": sp.StrictGreaterThan, ">=": sp.GreaterThan}


def _fmt_interval(sol, var):
    name = var.name
    if isinstance(sol, sp.Interval):
        lo, hi = sol.left, sol.right
        right_sep = "<" if sol.right_open else "<="
        if lo == -sp.oo:
            return f"{name} {right_sep} {fmt(hi)}"
        left_sep = ">" if sol.left_open else ">="
        if hi == sp.oo:
            return f"{name} {left_sep} {fmt(lo)}"
        lsep = "<" if sol.left_open else "<="
        rsep = "<" if sol.right_open else "<="
        return f"{fmt(lo)} {lsep} {name} {rsep} {fmt(hi)}"
    if isinstance(sol, sp.Union):
        return " or ".join(_fmt_interval(x, var) for x in sol.args)
    if isinstance(sol, sp.FiniteSet):
        return ", ".join(fmt(x) for x in sol)
    return fmt(sol)


def _h_solve(rest):
    a = _args(rest, 4)
    eq_text = a[0]
    eq = _eq(eq_text)
    var = None
    lo = hi = None
    rest_args = a[1:]
    if rest_args and re.fullmatch(r"[A-Za-z]", rest_args[0].strip()):
        var = symbol(rest_args[0].strip()); rest_args = rest_args[1:]
    if len(rest_args) >= 2:
        lo, hi = _num(rest_args[0]), _num(rest_args[1])
    if var is None:
        var = _var_of(eq)
        if var is None:
            raise CalcError("ask: which letter should I solve for?")
    if lo is not None:
        try:
            sol = sp.solveset(eq, var, domain=sp.Interval(lo, hi))
            vals = sorted(sol, key=lambda s: float(sp.N(s))) if isinstance(sol, sp.FiniteSet) else None
            if vals is not None:
                return _fmt_sols(_check_roots(eq, var, vals), var) or "no solution"
            return _fmt_interval(sol, var)
        except Exception:
            pass
    sols = sp.solve(eq, var, dict=False)
    sols = _check_roots(eq, var, sols)
    if lo is not None:
        sols = [s for s in sols if lo <= float(sp.N(s)) <= hi] if all(s.is_real is not False for s in sols) else sols
    if not sols:
        return "no solution"
    return ", ".join(fmt(s) for s in sols)


def _h_system(rest):
    a = _args(rest, 2); _need(a, 2, "system")
    eqs = [_eq(x) for x in a]
    vars_ = sorted(set().union(*[e.free_symbols for e in eqs]) - {sp.I}, key=lambda s: s.name)
    sol = sp.solve(eqs, vars_, dict=True)
    if not sol: return "no solution"
    s = sol[0]
    # verify by substitution
    for e in eqs:
        if sp.simplify(e.subs(s)) != 0: return "no solution"
    return ", ".join(f"{v.name} = {fmt(s[v])}" for v in vars_ if v in s)


def _h_ineq(rest):
    r = find_relation(rest)
    if not r or r[1] not in _OPS:
        raise CalcError("ineq needs <, <=, > or >=")
    lhs, rhs = parse_expr(r[0]), parse_expr(r[2])
    var = _var_of(lhs - rhs)
    if var is None: raise CalcError("ask: which letter?")
    rel = _OPS[r[1]](lhs - rhs, 0)
    sol = sp.solveset(rel, var, domain=sp.S.Reals)
    return _fmt_interval(sol, var)


def _h_nsolve(rest):
    a = _args(rest, 3); _need(a, 2, "nsolve")
    if find_relation(a[0]):
        eq = _eq(a[0])
        var = symbol(a[1].strip()) if len(a) > 1 and re.fullmatch(r"[A-Za-z]", a[1].strip()) else _var_of(eq)
        guess = _num(a[2]) if len(a) > 2 else 0
    else:
        eq = parse_expr(a[0]); var = _var_of(eq); guess = _num(a[1])
    val = float(sp.nsolve(eq, var, float(guess)))
    return f"about {val:.6g}"


# ---------------------------------------------------------------- trig / complex / logs extras
def _h_trig(cmd, rest):
    a = _args(rest, 3)
    if cmd == "todeg":
        return fmt_with_approx(_simp(parse_expr(rest) * 180 / sp.pi)) + "°"
    if cmd == "torad":
        return fmt_with_approx(_simp(parse_expr(rest) * sp.pi / 180))
    if cmd == "trigexpand":
        return fmt(sp.expand_trig(parse_expr(rest)))
    if cmd == "same":
        _need(a, 2, cmd)
        d = _simp(parse_expr(a[0]) - parse_expr(a[1]))
        if d != 0 and (parse_expr(a[0]).has(sp.sin, sp.cos, sp.tan) or parse_expr(a[1]).has(sp.sin, sp.cos, sp.tan)):
            d = sp.trigsimp(parse_expr(a[0]) - parse_expr(a[1]))
        return "yes" if d == 0 else "no"
    if cmd == "polar":
        e = sp.simplify(parse_expr(rest))
        r = _simp(sp.Abs(e)); ang = sp.arg(e)
        deg = _simp(ang * 180 / sp.pi)
        deg_s = fmt(deg) if deg.is_number and not deg.has(sp.pi) else f"{float(sp.N(deg)):.6g}"
        if deg_s.endswith(".0"): deg_s = deg_s[:-2]
        return f"length {fmt(r)}, angle {deg_s}°"
    if cmd == "triangle":
        return _triangle(a)
    raise CalcError(f"unknown command {cmd}")


def _triangle(a):
    known = {}
    for part in a:
        r = find_relation(part)
        if not r or r[1] not in ("=", "=="):
            raise CalcError(f"triangle input like a=3, got {part!r}")
        key = r[0].strip()
        if key not in "abcABC":
            raise CalcError("triangle keys are a b c (sides) and A B C (angles)")
        val = parse_expr(r[2])
        if key.isupper():
            val = val * sp.pi / 180 if "deg" not in r[2] else val
            # parser already turns 'deg' into radians; strip double conversion safety:
            if "deg" in r[2]:
                val = parse_expr(r[2])
        known[key] = val
    sides = {k: known[k] for k in "abc" if k in known}
    angs = {k: known[k] for k in "ABC" if k in known}
    labels = {"a": "A", "b": "B", "c": "C"}
    # SSS
    if len(sides) == 3 and not angs:
        x, y, z = (sp.simplify(sides[k]) for k in "abc")
        if x + y <= z or y + z <= x or z + x <= y:
            raise CalcError("those sides cannot make a triangle")
        A = sp.acos((y**2 + z**2 - x**2) / (2 * y * z))
        B = sp.acos((x**2 + z**2 - y**2) / (2 * x * z))
        C = sp.pi - A - B
        f = lambda v: f"{math.degrees(float(sp.N(v))):.2f}".rstrip("0").rstrip(".")
        return f"angles {f(A)}°, {f(B)}°, {f(C)}°"
    # two sides + included angle -> exact third side then angles
    if len(sides) == 2 and len(angs) == 1:
        (k1, v1), (k2, v2) = sides.items()
        missing = (set("abc") - set(sides)).pop()
        inc = labels[missing]
        if inc in angs:
            c2 = v1**2 + v2**2 - 2 * v1 * v2 * sp.cos(angs[inc])
            third = _simp(sp.sqrt(c2))
            return f"{missing} = {fmt(third)}, about {float(sp.N(third)):.6g}"
    # general numeric fallback: law of sines / cosines via nsolve on missing pieces
    unknowns, eqs = [], []
    allv = dict(known)
    for k in "abc":
        if k not in allv: allv[k] = symbol("t_" + k); unknowns.append(allv[k])
    for k in "ABC":
        if k not in allv: allv[k] = symbol("t_" + k); unknowns.append(allv[k])
    a_, b_, c_ = allv["a"], allv["b"], allv["c"]
    A_, B_, C_ = allv["A"], allv["B"], allv["C"]
    eqs = [sp.Eq(a_**2, b_**2 + c_**2 - 2 * b_ * c_ * sp.cos(A_)),
           sp.Eq(b_**2, a_**2 + c_**2 - 2 * a_ * c_ * sp.cos(B_)),
           sp.Eq(A_ + B_ + C_, sp.pi)]
    try:
        sol = sp.nsolve(eqs[:len(unknowns)], unknowns, [1.0] * len(unknowns), tol=1e-14, maxsteps=200)
    except Exception as ex:
        raise CalcError(f"cannot solve triangle: {ex}")
    out = []
    for u in unknowns:
        v = float(sol[list(unknowns).index(u)])
        key = u.name[2:]
        out.append(f"{key} = {v:.6g}" + ("°" if key.isupper() else ""))
    return ", ".join(out)


# ---------------------------------------------------------------- calculus
def _term_deg(term, varpers):
    try:
        return sp.degree(term, varpers)
    except Exception:
        return -1 if varpers not in term.free_symbols else 999


def _h_calculus(cmd, rest):
    a = _args(rest, 4)
    if cmd == "diff":
        e = parse_expr(a[0]); var = _var_of(e, explicit=a[1] if len(a) > 1 else None)
        order = _int(a[2]) if len(a) > 2 else 1
        if order < 0: raise CalcError("differentiation order cannot be negative")
        return fmt(sp.diff(e, var, order))
    if cmd == "integrate":
        e = parse_expr(a[0]); var = _var_of(e, explicit=a[1] if len(a) > 1 and re.fullmatch(r"[A-Za-z]", a[1].strip()) else None)
        if len(a) >= 4 and not re.fullmatch(r"[A-Za-z]", a[1].strip()):
            raise CalcError("integrate definite form: integrate expr, x, lo, hi")
        if len(a) >= 3 and re.fullmatch(r"[A-Za-z]", a[1].strip()):
            lo, hi = _num(a[2]), _num(a[3]) if len(a) > 3 else None
            if hi is not None:
                val = sp.integrate(e, (var, lo, hi))
                return fmt_with_approx(_simp(val))
        val = sp.integrate(e, var)
        return f"{fmt(val)} + C"
    if cmd == "limit":
        _need(a, 3, cmd); e = parse_expr(a[0])
        var = symbol(a[1].strip()) if re.fullmatch(r"[A-Za-z]", a[1].strip()) else _var_of(e)
        pt = _num(a[2])
        return fmt_with_approx(_simp(sp.limit(e, var, pt)))
    if cmd == "series":
        _need(a, 4, cmd); e = parse_expr(a[0])
        var = symbol(a[1].strip()) if re.fullmatch(r"[A-Za-z]", a[1].strip()) else _var_of(e)
        pt, n = _num(a[2]), _int(a[3])
        if n < 0 or n > 50: raise CalcError("series terms must be 0..50")
        s = sp.series(e, var, pt, n).removeO()
        terms = sorted(sp.Add.make_args(s), key=lambda t: _term_deg(t, var))
        out = ""
        for t in terms:
            ts = fmt(t)
            out += ts if not out else (f" - {ts[1:]}" if ts.startswith("-") else f" + {ts}")
        return out + " + ..." if terms else fmt(s)
    if cmd == "tangent":
        _need(a, 2, cmd); e = parse_expr(a[0])
        var = _var_of(e, explicit=a[2] if len(a) > 2 else None)
        pt = _num(a[1]); slope = sp.diff(e, var).subs(var, pt)
        yv = e.subs(var, pt); inter = _simp(yv - slope * pt)
        eq = slope * var + inter
        return "y = " + fmt(_simp(eq)).replace("**", "^")
    if cmd == "extrema":
        e = parse_expr(a[0]); var = _var_of(e, explicit=a[1] if len(a) > 1 else None)
        d1 = sp.diff(e, var); crit = _check_roots(d1, var, sp.solve(d1, var))
        d2 = sp.diff(e, var, 2)
        maxs, mins = [], []
        for c in crit:
            if c.is_real is False: continue
            second = sp.N(d2.subs(var, c))
            if complex(second).real < 0: maxs.append((c, _simp(e.subs(var, c))))
            elif complex(second).real > 0: mins.append((c, _simp(e.subs(var, c))))
        parts = [f"max at ({fmt(c)}, {fmt(v)})" for c, v in maxs] + \
                [f"min at ({fmt(c)}, {fmt(v)})" for c, v in mins]
        return ", ".join(parts) if parts else "no local max/min"
    if cmd == "nintegrate":
        _need(a, 4, cmd); e = parse_expr(a[0])
        var = symbol(a[1].strip())
        val = float(sp.N(sp.Integral(e, (var, _num(a[2]), _num(a[3])))))
        return f"about {val:.6g}"
    raise CalcError(f"unknown command {cmd}")


def _h_vector_calc(cmd, rest):
    a = _args(rest, 6)
    if cmd == "grad":
        e = parse_expr(a[0])
        vars_ = [symbol(a[i].strip()) for i in range(1, len(a))] or \
                sorted(e.free_symbols, key=lambda s: s.name)
        return "[" + ", ".join(fmt(sp.diff(e, v)) for v in vars_) + "]"
    if cmd in ("divergence", "curl"):
        vec = _parse_vector(a[0])
        vars_ = [symbol("x"), symbol("y"), symbol("z")]
        if cmd == "divergence":
            if len(vec) != 3: raise CalcError("divergence needs 3 parts [fx, fy, fz]")
            return fmt(_simp(sum(sp.diff(vec[i], vars_[i]) for i in range(3))))
        if len(vec) != 3: raise CalcError("curl needs 3 parts [fx, fy, fz]")
        fx, fy, fz = vec; x, y, z = vars_
        out = [sp.diff(fz, y) - sp.diff(fy, z), sp.diff(fx, z) - sp.diff(fz, x), sp.diff(fy, x) - sp.diff(fx, y)]
        return "[" + ", ".join(fmt(_simp(v)) for v in out) + "]"
    if cmd == "dblintegrate":
        _need(a, 6, cmd); e = parse_expr(a[0])
        pairs = [(symbol(a[i].strip()), _num(a[i + 1]), _num(a[i + 2])) for i in (1, 4)]
        return fmt_with_approx(_simp(sp.integrate(e, *pairs[1], *pairs[0]) if False else sp.integrate(sp.integrate(e, pairs[1]), pairs[0])))
    raise CalcError(f"unknown command {cmd}")


def _h_ode(rest):
    a = _args(rest, 3)
    eq_text = a[0]
    # y'' -> Y2, y' -> Y1 (parser specials), dependent var defaults y(x)
    dep = "y"
    m = re.search(r"([A-Za-z])\s*(?:''|')", eq_text)
    if m: dep = m.group(1)
    x = symbol("x"); yfun = sp.Function(dep)
    specials = {"Y1": sp.Derivative(yfun(x), x), "Y2": sp.Derivative(yfun(x), x, 2), dep: yfun(x)}
    txt = re.sub(r"([A-Za-z])''", "Y2", eq_text)
    txt = re.sub(r"([A-Za-z])'", "Y1", txt)
    r = find_relation(txt)
    if not r or r[1] not in ("=", "=="):
        lhs, rhs = parse_expr(txt, specials=specials), sp.Integer(0)
    else:
        lhs, rhs = parse_expr(r[0], specials=specials), parse_expr(r[2], specials=specials)
    eq = sp.Eq(lhs, rhs)
    ics = {}
    for part in a[1:]:
        mm = re.fullmatch(r"\s*([A-Za-z])\(([^)]+)\)\s*=\s*(.+)", part)
        if not mm:
            mm2 = re.fullmatch(r"\s*([A-Za-z])(\d+)?\(([^)]+)\)\s*=\s*(.+)", part)
            raise CalcError(f"ODE condition like y(0)=1 expected, got {part!r}")
        ics[yfun(x).subs(x, parse_expr(mm.group(2)))] = parse_expr(mm.group(3))
    sol = sp.dsolve(eq, yfun(x), ics=ics or None)
    sols = sol.args if isinstance(sol, sp.Tuple) else [sol]
    def clean(e):
        s = fmt(e)
        s = s.replace(f"{dep}(x)", dep).replace("exp(x)", "e^x")
        s = re.sub(r"C1", "C", s) if len(sols) == 1 else s
        return s
    return ", ".join(clean(s.args[0]) + " = " + clean(s.args[1]) for s in sols)


# ---------------------------------------------------------------- sums / transforms
def _h_sums(cmd, rest):
    a = _args(rest, 4)
    if cmd in ("sum", "product"):
        _need(a, 4, cmd)
        var = symbol(a[1].strip()) if re.fullmatch(r"[A-Za-z]", a[1].strip()) else _var_of(parse_expr(a[0]))
        e = parse_expr(a[0], specials={var.name: var})
        lo_e, hi_e = parse_expr(a[2], specials={var.name: symbol(var.name)}), parse_expr(a[3])
        lo = _num(a[2]) if a[2].strip() not in ("inf",) else sp.Integer(1)
        hi = sp.oo if a[3].strip() in ("inf", "infinity", "∞") else _num(a[3])
        obj = sp.Sum(e, (var, lo, hi)) if cmd == "sum" else sp.Product(e, (var, lo, hi))
        return fmt_with_approx(_simp(obj.doit()))
    if cmd == "aterm":
        _need(a, 3, cmd); first, step, pos = (_num(x) for x in a[:3])
        if _int(a[2]) < 1: raise CalcError("position must be at least 1")
        return fmt(_simp(first + (pos - 1) * step))
    if cmd == "gterm":
        _need(a, 3, cmd); first, ratio, pos = (_num(x) for x in a[:3])
        if _int(a[2]) < 1: raise CalcError("position must be at least 1")
        return fmt(_simp(first * ratio ** (pos - 1)))
    raise CalcError(f"unknown command {cmd}")


def _h_transforms(cmd, rest):
    a = _args(rest, 2)
    if cmd == "laplace":
        e = parse_expr(a[0]); var = _var_of(e, explicit=a[1] if len(a) > 1 else None) or symbol("t")
        if var == symbol("x"): var = symbol("t")
        return fmt(_simp(sp.laplace_transform(e, var, symbol("s"))[0]))
    if cmd == "invlaplace":
        e = parse_expr(a[0]); var = _var_of(e, explicit=a[1] if len(a) > 1 else None) or symbol("s")
        if var == symbol("x"): var = symbol("s")
        val = sp.inverse_laplace_transform(e, var, symbol("t"))
        val = val.xreplace({sp.Heaviside(symbol("t")): sp.Integer(1)})
        return fmt(_simp(val))
    if cmd == "fourier":
        e = parse_expr(a[0]); var = _var_of(e) or symbol("x")
        return fmt(_simp(sp.fourier_transform(e, var, symbol("k"))))
    raise CalcError(f"unknown command {cmd}")


# ---------------------------------------------------------------- matrices / vectors
def _h_matrix(cmd, rest):
    a = _args(rest, 2)
    A = _parse_matrix(a[0])
    if cmd == "madd":
        _need(a, 2, cmd); B = _parse_matrix(a[1])
        if A.shape != B.shape: raise CalcError("matrices must have the same shape to add")
        return fmt(A + B)
    if cmd == "mmul":
        _need(a, 2, cmd); B = _parse_matrix(a[1])
        if A.cols != B.rows: raise CalcError("cannot multiply: columns of first != rows of second")
        return fmt(A * B)
    if cmd == "transpose": return fmt(A.T)
    if cmd == "det":
        if A.rows != A.cols: raise CalcError("determinant needs a square matrix")
        return fmt(_simp(A.det()))
    if cmd == "inv":
        if A.rows != A.cols: raise CalcError("inverse needs a square matrix")
        try: inv = A.inv()
        except Exception: raise CalcError("matrix has no inverse (determinant is 0)")
        if _simp(A * inv - sp.eye(A.rows)) != sp.zeros(A.rows):  # plan: verify
            raise CalcError("inverse check failed")
        return fmt(inv)
    if cmd == "rank": return str(A.rank())
    if cmd == "rref": return fmt(A.rref()[0])
    if cmd == "eigen":
        vals = sorted(A.eigenvals().keys(), key=lambda v: float(sp.N(v)) if v.is_real else 0)
        return ", ".join(fmt(v) for v in vals)
    raise CalcError(f"unknown command {cmd}")


def _h_vector(cmd, rest):
    a = _args(rest, 2)
    v = [sp.simplify(x) for x in _parse_vector(a[0])]
    if cmd == "dot":
        _need(a, 2, cmd); w = _parse_vector(a[1])
        if len(v) != len(w): raise CalcError("vectors must have the same length")
        return fmt(_simp(sum(x * y for x, y in zip(v, w))))
    if cmd == "cross":
        _need(a, 2, cmd); w = _parse_vector(a[1])
        if len(v) != 3 or len(w) != 3: raise CalcError("cross needs 3D vectors [x,y,z]")
        return "[" + ", ".join(fmt(_simp(c)) for c in sp.Matrix(v).cross(sp.Matrix(w))) + "]"
    if cmd == "norm":
        return fmt_with_approx(_simp(sp.sqrt(sum(x**2 for x in v))))
    if cmd == "angle":
        _need(a, 2, cmd); w = _parse_vector(a[1])
        if len(v) != len(w): raise CalcError("vectors must have the same length")
        dot = sum(x * y for x, y in zip(v, w))
        nv = sp.sqrt(sum(x**2 for x in v)); nw = sp.sqrt(sum(x**2 for x in w))
        ang = float(sp.N(sp.acos(_simp(dot / (nv * nw))))) * 180 / math.pi
        return f"{ang:.6g}°"
    raise CalcError(f"unknown command {cmd}")


# ---------------------------------------------------------------- shapes / geometry / stats / prob
def _shape_area(shape, d):
    pi = sp.pi
    if shape == "circle": return pi * d[0]**2
    if shape == "square": return d[0]**2
    if shape == "rectangle": return d[0] * d[1]
    if shape == "triangle":
        if len(d) == 3:
            s = sum(d) / 2
            return sp.sqrt(s * (s - d[0]) * (s - d[1]) * (s - d[2]))
        return d[0] * d[1] / 2
    if shape == "parallelogram": return d[0] * d[1]
    if shape == "trapezoid": return (d[0] + d[1]) * d[2] / 2
    if shape == "ellipse": return pi * d[0] * d[1]
    raise CalcError(f"unknown shape {shape!r}")


def _shape_volume(shape, d):
    pi = sp.pi
    if shape == "sphere": return 4 * pi * d[0]**3 / 3
    if shape == "cylinder": return pi * d[0]**2 * d[1]
    if shape == "cone": return pi * d[0]**2 * d[1] / 3
    if shape == "cube": return d[0]**3
    if shape == "cuboid": return d[0] * d[1] * d[2]
    if shape == "rectangular prism": return d[0] * d[1] * d[2]
    raise CalcError(f"unknown shape {shape!r}")


def _h_shapes(cmd, rest):
    a = _args(rest, 4); _need(a, 2, cmd)
    shape = a[0].strip().lower()
    dims = [_num(x) for x in a[1:]]
    if any(float(sp.N(d)) <= 0 for d in dims):
        raise CalcError("sizes must be positive")
    val = _shape_area(shape, dims) if cmd == "area" else _shape_volume(shape, dims)
    val = _simp(val)
    if val.is_Integer or (isinstance(val, sp.Rational) and val.q == 1):
        return fmt(val)
    return f"{fmt(val)}, about {float(sp.N(val)):.2f}"


def _h_geometry(cmd, rest):
    a = _args(rest, 2); _need(a, 2, cmd)
    if cmd in ("distance", "midpoint"):
        p, q = _parse_point(a[0]), _parse_point(a[1])
        if cmd == "distance":
            return fmt_with_approx(_simp(sp.sqrt(sum((x - y) ** 2 for x, y in zip(p, q)))))
        m = [_simp((x + y) / 2) for x, y in zip(p, q)]
        return f"({fmt(m[0])}, {fmt(m[1])})"
    if cmd == "line":
        p, q = [_parse_point(x) for x in a[:2]]
        if p[0] == q[0]:
            if p[1] == q[1]: raise CalcError("same point twice: no unique line")
            return f"x = {fmt(p[0])}"
        m = _simp((q[1] - p[1]) / (q[0] - p[0])); b = _simp(p[1] - m * p[0])
        x, y = symbol("x"), symbol("y")
        return "y = " + fmt(_simp(m * x + b))
    if cmd == "crosspoint":
        eqs = [_eq(a[0]), _eq(a[1])]
        sol = sp.solve(eqs, [symbol("x"), symbol("y")], dict=True)
        if not sol: return "no single cross point"
        s = sol[0]
        return f"({fmt(s[symbol('x')])}, {fmt(s[symbol('y')])})"
    raise CalcError(f"unknown command {cmd}")


def _h_stats(cmd, rest):
    a = _args(rest, 2)
    if cmd == "regress":
        pts = [_parse_point(x) for x in a]
        xs = [float(sp.N(p[0])) for p in pts]; ys = [float(sp.N(p[1])) for p in pts]
        n = len(pts); mx, my = sum(xs) / n, sum(ys) / n
        slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
        inter = my - slope * mx
        return f"y = {fmt(_simp(sp.nsimplify(slope, rational=False)))}x + {inter:g}" \
            if abs(inter) > 1e-12 else f"y = {slope:g}x"
    vals = [_num(x) for x in a]
    fv = [float(sp.N(v)) for v in vals]
    if cmd == "mean": return fmt_with_approx(_simp(sum(vals) / len(vals)))
    if cmd == "median":
        s = sorted(fv); n = len(s)
        med = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
        return fmt(sp.nsimplify(med, rational=True)) if float(med).is_integer() is False else str(int(med)) if float(med).is_integer() else str(med)
    if cmd == "mode":
        from collections import Counter
        c = Counter(vals); top = max(c.values())
        modes = [v for v, k in c.items() if k == top]
        return ", ".join(fmt(v) for v in modes)
    if cmd in ("pstdev", "stdev"):
        if cmd == "stdev" and len(fv) < 2: raise CalcError("sample stdev needs at least 2 values")
        m = sum(fv) / len(fv)
        var = sum((v - m) ** 2 for v in fv) / (len(fv) if cmd == "pstdev" else len(fv) - 1)
        sd = math.sqrt(var)
        return str(int(sd)) if abs(sd - round(sd)) < 1e-12 else f"about {sd:.6g}" if cmd == "stdev" else f"{sd:.6g}"
    raise CalcError(f"unknown command {cmd}")


def _h_prob(cmd, rest):
    a = _args(rest, 3)
    if cmd == "ncr":
        _need(a, 2, cmd); n, r = _int(a[0]), _int(a[1])
        if r < 0 or r > n: raise CalcError("ncr needs 0 <= wins <= tries")
        return str(math.comb(n, r))
    if cmd == "npr":
        _need(a, 2, cmd); n, r = _int(a[0]), _int(a[1])
        if r < 0 or r > n: raise CalcError("npr needs 0 <= picks <= total")
        return str(math.perm(n, r))
    if cmd == "binom":
        _need(a, 3, cmd); n, k, p = _int(a[0]), _int(a[1]), float(sp.N(_num(a[2])))
        if not 0 <= p <= 1 or k < 0 or k > n: raise CalcError("binom needs 0<=p<=1 and 0<=wins<=tries")
        return f"{math.comb(n, k) * p**k * (1 - p) ** (n - k):.10g}"
    if cmd == "poisson":
        _need(a, 2, cmd); k, lam = _int(a[0]), float(sp.N(_num(a[1])))
        if k < 0 or lam < 0: raise CalcError("poisson needs non-negative inputs")
        return f"about {math.exp(-lam) * lam**k / math.factorial(k):.6g}"
    if cmd == "normalcdf":
        _need(a, 3, cmd); v, mu, sd = (float(sp.N(_num(x))) for x in a[:3])
        if sd <= 0: raise CalcError("spread must be positive")
        return f"about {(0.5 * (1 + math.erf((v - mu) / (sd * math.sqrt(2))))):.6g}"
    raise CalcError(f"unknown command {cmd}")


# ---------------------------------------------------------------- optimization / logic / units
def _h_optimize(cmd, rest):
    a = _args(rest, 5)
    e = parse_expr(a[0])
    vars_ = sorted(e.free_symbols - {sp.I}, key=lambda s: s.name)
    if len(a) > 1:  # constrained -> linear programming if everything is linear
        from scipy.optimize import linprog
        import numpy as np
        cons = []
        allvars = set(vars_)
        parsed = []
        for part in a[1:]:
            r = find_relation(part)
            if not r: raise CalcError(f"constraint like x+y<=4 expected, got {part!r}")
            lhs, rhs = parse_expr(r[0]), parse_expr(r[2])
            expr = lhs - rhs
            allvars |= expr.free_symbols
            parsed.append((expr, r[1]))
        vars_ = sorted(allvars - {sp.I}, key=lambda s: s.name)
        c = [float(-sp.N(sp.expand(e).coeff(v))) if cmd == "maximize" else float(sp.N(sp.expand(e).coeff(v))) for v in vars_]
        # objective constant would need handling; plan form is linear homogeneous
        if sp.expand(e).subs({v: 0 for v in vars_}) != 0:
            raise CalcError("constrained form needs a linear objective like 3x+2y")
        A_ub, b_ub, A_eq, b_eq, bounds = [], [], [], [], []
        for expr, op in parsed:
            row = [float(sp.N(sp.expand(expr).coeff(v))) for v in vars_]
            const = float(sp.N(sp.expand(expr).subs({v: 0 for v in vars_})))
            if op in ("<=", "<"):
                A_ub.append(row); b_ub.append(-const)
            elif op in (">=", ">"):
                A_ub.append([-x for x in row]); b_ub.append(const)
            else:
                A_eq.append(row); b_eq.append(-const)
        bounds = [(0, None)] * len(vars_)  # tightened below if no >=0 present? plain bounds ok for plan case
        # only pin >=0 bounds when the matching constraint actually appears
        bounds = [(None, None)] * len(vars_)
        for expr, op in parsed:
            r2 = find_relation("x>=0")  # placeholder no-op
            if op == ">=" and sp.expand(expr).is_Add is False:
                pass
        for idx, v in enumerate(vars_):
            # detect v>=0 / v<=bound style single-var constraints
            for expr, op in parsed:
                if expr.free_symbols == {v} and sp.expand(expr).coeff(v) == 1:
                    if op == ">=": bounds[idx] = (bounds[idx][0] if bounds[idx][0] is not None else -float(sp.N(expr.subs(v, 0))), bounds[idx][1])
        res = linprog(c, A_ub=A_ub or None, b_ub=b_ub or None, A_eq=A_eq or None, b_eq=b_eq or None,
                      bounds=bounds, method="highs")
        if not res.success:
            raise CalcError("no feasible optimum found")
        point = {v: sp.nsimplify(res.x[i], rational=True) for i, v in enumerate(vars_)}
        val = _simp(e.subs(point))
        return f"{fmt(val)} at " + ", ".join(f"{v.name} = {fmt(point[v])}" for v in vars_)
    # unconstrained single variable: critical points
    if len(vars_) != 1:
        raise CalcError("ask: which letter? unconstrained minimize/maximize needs one letter")
    var = vars_[0]
    crit = _check_roots(sp.diff(e, var), var, sp.solve(sp.diff(e, var), var))
    d2 = sp.diff(e, var, 2); best = None
    for cpt in crit:
        second = complex(sp.N(d2.subs(var, cpt))).real
        if (cmd == "minimize" and second > 0) or (cmd == "maximize" and second < 0):
            val = _simp(e.subs(var, cpt))
            return f"{fmt(val)} at {var.name} = {fmt(cpt)}"
    return "no local optimum found"


def _h_logic(cmd, rest):
    a = _args(rest, 3)
    if cmd in ("union", "intersection"):
        _need(a, 2, cmd)
        def pset(t):
            t = t.strip()
            if not (t.startswith("{") and t.endswith("}")):
                raise CalcError("sets look like {1,2}")
            inner = t[1:-1].strip()
            return {parse_expr(x) for x in split_top(inner)} if inner else set()
        s1, s2 = pset(a[0]), pset(a[1])
        out = s1 | s2 if cmd == "union" else s1 & s2
        def key(v):
            try: return float(sp.N(v))
            except Exception: return str(v)
        return "{" + ", ".join(fmt(v) for v in sorted(out, key=key)) + "}"
    if cmd == "shortest":
        _need(a, 3, cmd)
        import networkx as nx
        g = nx.Graph()
        inner = a[0].strip()
        if not (inner.startswith("[") and inner.endswith("]")):
            raise CalcError("graph looks like [A-B:4, B-C:2]")
        for edge in split_top(inner[1:-1]):
            m = re.fullmatch(r"\s*([A-Za-z0-9]+)\s*-\s*([A-Za-z0-9]+)\s*:\s*(.+)", edge)
            if not m: raise CalcError(f"edge like A-B:4 expected, got {edge!r}")
            g.add_edge(m.group(1), m.group(2), weight=float(m.group(3)))
        src, dst = a[1].strip(), a[2].strip()
        try:
            path = nx.dijkstra_path(g, src, dst, weight="weight")
            cost = nx.dijkstra_path_length(g, src, dst, weight="weight")
        except Exception:
            raise CalcError("no path between those points")
        cost_s = str(int(cost)) if float(cost).is_integer() else f"{cost:g}"
        return " → ".join(path) + f", cost {cost_s}"
    # logic / truthtable over capital letters
    text = rest.strip()
    vars_ = sorted(set(re.findall(r"[A-Z]", text)))
    if not vars_:
        raise CalcError("logic needs capital letters like A, B")
    syms = {v: symbol(v) for v in vars_}
    expr_txt = re.sub(r"\bnot\b", "~", text, flags=re.I)
    expr_txt = re.sub(r"\band\b", "&", expr_txt, flags=re.I)
    expr_txt = re.sub(r"\bor\b", "|", expr_txt, flags=re.I)
    # safe eval via our parser on boolean ops is not supported; use sympy parse on validated letters/&/| only
    if re.search(r"[^A-Z\s&|~()]", expr_txt):
        raise CalcError("logic accepts only letters, and, or, not, brackets")
    e = sp.sympify(expr_txt, locals={v: sp.Symbol(v) for v in vars_}, evaluate=True)
    if cmd == "logic":
        return fmt(sp.simplify_logic(e))
    rows = [" ".join(vars_) + " | result"]
    for bits in range(2 ** len(vars_)):
        subs = {symbol(vars_[i]): bool(bits >> (len(vars_) - 1 - i) & 1) for i in range(len(vars_))}
        val = e.subs(subs)
        rows.append(" ".join("T" if subs[symbol(v)] else "F" for v in vars_) + " | " + ("T" if val is sp.true or val else "F"))
    return "\n".join(rows)


def _h_units(cmd, rest):
    a = _args(rest, 3)
    if cmd == "convert":
        _need(a, 3, cmd); val = float(sp.N(_num(a[0])))
        u1, u2 = a[1].strip(), a[2].strip()
        temp = {"degc", "degf", "k", "kelvin", "celsius", "fahrenheit"}
        if u1.lower() in temp or u2.lower() in temp:
            def to_c(v, u):
                u = u.lower()
                return v if u in ("degc", "celsius") else (v - 32) * 5 / 9 if u in ("degf", "fahrenheit") else v - 273.15
            def from_c(v, u):
                u = u.lower()
                return v if u in ("degc", "celsius") else v * 9 / 5 + 32 if u in ("degf", "fahrenheit") else v + 273.15
            out = from_c(to_c(val, u1), u2)
            return str(int(out)) if abs(out - round(out)) < 1e-9 else f"about {out:.6g}"
        # built-in table (pint's registry fails to load in this environment)
        units = {
            "m": ("length", 1.0), "meter": ("length", 1.0), "meters": ("length", 1.0), "metre": ("length", 1.0),
            "km": ("length", 1000.0), "cm": ("length", 0.01), "mm": ("length", 0.001),
            "mile": ("length", 1609.344), "miles": ("length", 1609.344),
            "inch": ("length", 0.0254), "in": ("length", 0.0254), "ft": ("length", 0.3048),
            "foot": ("length", 0.3048), "feet": ("length", 0.3048), "yard": ("length", 0.9144), "yd": ("length", 0.9144),
            "kg": ("mass", 1.0), "kilogram": ("mass", 1.0), "g": ("mass", 0.001), "gram": ("mass", 0.001),
            "lb": ("mass", 0.45359237), "pound": ("mass", 0.45359237), "oz": ("mass", 0.028349523125),
            "tonne": ("mass", 1000.0), "t": ("mass", 1000.0),
            "s": ("time", 1.0), "sec": ("time", 1.0), "second": ("time", 1.0),
            "min": ("time", 60.0), "minute": ("time", 60.0), "h": ("time", 3600.0),
            "hour": ("time", 3600.0), "day": ("time", 86400.0),
            "l": ("volume", 0.001), "liter": ("volume", 0.001), "litre": ("volume", 0.001),
            "ml": ("volume", 1e-6), "m3": ("volume", 1.0),
            "kmh": ("speed", 1 / 3.6), "km/h": ("speed", 1 / 3.6), "mph": ("speed", 0.44704),
            "ms": ("speed", 1.0),
        }
        k1, k2 = u1.lower(), u2.lower()
        if k1 not in units or k2 not in units:
            raise CalcError(f"unknown unit in convert {u1!r} -> {u2!r}")
        g1, f1 = units[k1]; g2, f2 = units[k2]
        if g1 != g2:
            raise CalcError(f"cannot convert {g1} to {g2}")
        out = val * f1 / f2
        return str(int(out)) if float(out).is_integer() else f"about {float(out):.6g}"
    if cmd == "days":
        _need(a, 2, cmd)
        def pdate(t):
            t = t.strip().replace("/", "-")
            try: return date.fromisoformat(t)
            except ValueError: raise CalcError(f"date like 2026-01-01 expected, got {t!r}")
        return str(abs((pdate(a[0]) - pdate(a[1])).days))
    if cmd == "simple":
        _need(a, 3, cmd); p, r, t = (_num(x) for x in a[:3])
        return f"{fmt(_simp(p * r * t / 100))} interest"
    if cmd == "compound":
        _need(a, 3, cmd); p, r, t = (_num(x) for x in a[:3])
        return f"{fmt(_simp(p * (1 + r / 100) ** t))} total"
    if cmd == "emi":
        _need(a, 3, cmd); p, annual, n = float(sp.N(_num(a[0]))), float(sp.N(_num(a[1]))), _int(a[2])
        if n <= 0: raise CalcError("months must be positive")
        rm = annual / 1200
        emi = p * rm / (1 - (1 + rm) ** -n) if rm else p / n
        return f"about {emi:.2f} per month"
    if cmd == "entropy":
        probs = [float(sp.N(_num(x))) for x in a]
        if any(p < 0 or p > 1 for p in probs): raise CalcError("probabilities must be between 0 and 1")
        h = -sum(p * math.log2(p) for p in probs if p > 0)
        return f"{h:g} bit" + ("s" if abs(h - 1) > 1e-12 else "")
    raise CalcError(f"unknown command {cmd}")


def _h_plot(rest):
    from pathlib import Path
    a = _args(rest, 4); _need(a, 4, "plot")
    e = parse_expr(a[0])
    var = symbol(a[1].strip()) if re.fullmatch(r"[A-Za-z]", a[1].strip()) else _var_of(e)
    lo, hi = float(sp.N(_num(a[2]))), float(sp.N(_num(a[3])))
    if hi <= lo: raise CalcError("plot end must be bigger than plot start")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    xs = np.linspace(lo, hi, 400)
    f = sp.lambdify(var, e, "numpy")
    fig, ax = plt.subplots()
    try:
        ys = f(xs)
    except Exception as ex:
        plt.close(fig); raise CalcError(f"cannot plot: {ex}")
    ax.plot(xs, ys); ax.set_xlabel(var.name)
    ax.set_title(f"{fmt(e)}")
    outdir = Path(__file__).resolve().parents[2] / "runs" / "plots"
    outdir.mkdir(parents=True, exist_ok=True)
    path = outdir / "plot.png"
    fig.savefig(path); plt.close(fig)
    return f"a graph picture: {path}"


# ---------------------------------------------------------------- dispatcher
_HANDLERS = {}
for _c in ("calc",):
    _HANDLERS[_c] = _calc
for _c in ("root", "percent", "change", "divmod", "round", "digits"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_arith(c, r))(_c)
for _c in ("isprime", "factorint", "divisors", "gcd", "lcm", "nextprime", "powmod", "modinv", "base", "factorial", "fib"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_numtheory(c, r))(_c)
for _c in ("simplify", "expand", "factor", "partfrac", "sub", "polydiv"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_algebra(c, r))(_c)
_HANDLERS["solve"] = _h_solve
_HANDLERS["system"] = _h_system
_HANDLERS["ineq"] = _h_ineq
_HANDLERS["nsolve"] = _h_nsolve
for _c in ("todeg", "torad", "trigexpand", "same", "triangle", "polar"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_trig(c, r))(_c)
for _c in ("diff", "integrate", "limit", "series", "tangent", "extrema", "nintegrate"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_calculus(c, r))(_c)
for _c in ("grad", "divergence", "curl", "dblintegrate"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_vector_calc(c, r))(_c)
_HANDLERS["ode"] = _h_ode
for _c in ("sum", "product", "aterm", "gterm"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_sums(c, r))(_c)
for _c in ("laplace", "invlaplace", "fourier"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_transforms(c, r))(_c)
for _c in ("madd", "mmul", "transpose", "det", "inv", "rank", "rref", "eigen"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_matrix(c, r))(_c)
for _c in ("dot", "cross", "norm", "angle"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_vector(c, r))(_c)
for _c in ("area", "volume"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_shapes(c, r))(_c)
for _c in ("distance", "midpoint", "line", "crosspoint"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_geometry(c, r))(_c)
for _c in ("mean", "median", "mode", "pstdev", "stdev", "regress"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_stats(c, r))(_c)
for _c in ("ncr", "npr", "binom", "poisson", "normalcdf"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_prob(c, r))(_c)
for _c in ("minimize", "maximize"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_optimize(c, r))(_c)
for _c in ("logic", "truthtable", "union", "intersection", "shortest"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_logic(c, r))(_c)
for _c in ("convert", "days", "simple", "compound", "emi", "entropy"):
    _HANDLERS[_c] = (lambda c: lambda r: _h_units(c, r))(_c)
_HANDLERS["plot"] = _h_plot


def run_command(text):
    """Run a fixed command like 'percent 25, 840'. Returns answer string."""
    text = text.strip()
    m = re.match(r"^([A-Za-z]+)\b\s*(.*)$", text, re.S)
    if not m:
        raise CalcError("expected a command like 'calc 1/3+1/6'")
    cmd, rest = m.group(1).lower(), m.group(2).strip()
    if cmd == "help":
        return "commands: " + ", ".join(COMMANDS)
    if cmd == "ask":
        return "ask: I need more information — what exactly should I calculate?"
    if cmd == "unsupported":
        return "unsupported: I cannot do this."
    h = _HANDLERS.get(cmd)
    if h is None:
        raise CalcError(f"unknown command {cmd!r} (try help)")
    if not rest and cmd not in ("help", "ask", "unsupported"):
        raise CalcError(f"{cmd} needs inputs, separated by commas (try help)")
    return h(rest)


# ---------------------------------------------------------------- plain-math reader (§1.1)
_PLAIN_FUNCS = set(FUNCS) | {"deg", "of"}
KNOWN_PLAIN_WORDS = _PLAIN_FUNCS | set(["pi", "tau", "e", "i", "inf", "infinity", "theta", "alpha", "beta", "phi"])


def is_plain_math(text):
    words = re.findall(r"[A-Za-z]{2,}", text)
    return all(w.lower() in KNOWN_PLAIN_WORDS for w in words)


def _plain_simplify(e):
    out = sp.cancel(e) if e.free_symbols else _simp(e)
    out = _simp(out)
    if out.has(sp.sin, sp.cos, sp.tan):
        out = sp.trigsimp(out)
    return out


def answer_plain(text):
    """Returns (kind, payload): 'answer' text | 'ask' question | 'model' (worded input)."""
    text = text.strip()
    first = re.match(r"^([A-Za-z]+)\b", text)
    if first and first.group(1).lower() in COMMANDS:
        cmd_txt = text
        return "answer", f"I read: {cmd_txt}. Answer: {run_command(cmd_txt)}"
    if not is_plain_math(text):
        return "model", None
    # ambiguous trailing percent: 840 + 10%
    m = re.search(r"(.+?)\s*([+-])\s*(\d+(?:\.\d+)?)\s*%\s*$", text)
    if m and not re.search(r"[A-Za-z]", m.group(1)) and re.fullmatch(r"[0-9+\-*/().\s%]+", text):
        base = parse_expr(m.group(1)); pct = float(m.group(3)) / 100
        sign = 1 if m.group(2) == "+" else -1
        a1 = _simp(base + sign * float(m.group(3)) / 100)
        a2 = _simp(base * (1 + sign * pct))
        return "ask", (f"Do you mean {fmt(a1)} or {fmt(a2)}? "
                       f"(I read: {text} — as an exact amount, or as a percentage of {fmt(base)}?)")
    rel = find_relation(text)
    if rel and rel[1] in ("<", "<=", ">", ">=", "≤", "≥"):
        lhs, rhs = parse_expr(rel[0]), parse_expr(rel[2])
        var = _var_of(lhs - rhs)
        if not (lhs - rhs).free_symbols:
            ok = {"<": lhs < rhs, "<=": lhs <= rhs, ">": lhs > rhs, ">=": lhs >= rhs}[rel[1]]
            return "answer", f"I read: {text}. Answer: {'true' if ok else 'false'}"
        if var is None:
            return "ask", f"Which letter should I solve for in: {text}?"
        sol = sp.solveset(_OPS[rel[1]](lhs - rhs, 0), var, domain=sp.S.Reals)
        return "answer", f"I read: {text}. Answer: {_fmt_interval(sol, var)}"
    if rel and rel[1] in ("=", "=="):
        lhs, rhs = parse_expr(rel[0]), parse_expr(rel[2])
        if not (lhs - rhs).free_symbols:
            return "answer", f"I read: {text}. Answer: {'true' if _simp(lhs) == _simp(rhs) else 'false'}"
        var = _var_of(lhs - rhs)
        if var is None:
            return "ask", f"Which letter should I solve for in: {text}?"
        eq = lhs - rhs
        sols = _check_roots(eq, var, sp.solve(eq, var))
        ans = ", ".join(f"{var.name} = {fmt(s)}" for s in sols) if sols else "no solution"
        return "answer", f"I read: {text}. Answer: {ans}"
    # ambiguity: tight vs left-to-right reading of divided juxtaposition
    e_std, p_std = parse_with_parser(text)
    if p_std.ambiguous:
        e_tight, _ = parse_with_parser(text, tight=True)
        r_std, r_tight = _plain_simplify(e_std), _plain_simplify(e_tight)
        if r_std != r_tight:
            return "answer", (f"I read: {text}. Two readings: left-to-right gives {fmt(r_std)}; "
                              f"treating the stuck-together part as one group gives {fmt(r_tight)}.")
    e = _plain_simplify(e_std)
    if e.free_symbols:
        ans = fmt(e) + excluded_values(e_std)
        sol_var = _var_of(e_std)
        return "answer", f"I read: {fmt(e) if False else text}. Answer: {ans}"
    return "answer", f"I read: {text}. Answer: {fmt_with_approx(e)}"


def answer(text):
    """Entry point used by the worker: plain reader first, model later (Step 2+)."""
    kind, payload = answer_plain(text)
    if kind == "model":
        return "This needs the model (worded request) — not built yet (Step 2+). " \
               "Try a fixed command or plain math, e.g. 'percent 25, 840' or '2x+5=15'."
    return payload
