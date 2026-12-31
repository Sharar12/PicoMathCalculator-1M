"""Safe math text -> SymPy (plan §1.1 + §3). Custom recursive-descent parser:
user text is never executed, tokenised against an allow-list first."""
import re
import sympy as sp


class CalcError(Exception):
    """User-facing error (wrong input / too large / unsupported)."""


_MAX_LEN = 2000
_MAX_TOKENS = 800
_MAX_FACTORIAL = 5000
_SYMBOLS = {}


def symbol(name):
    if name not in _SYMBOLS:
        _SYMBOLS[name] = sp.Symbol(name)
    return _SYMBOLS[name]


def split_top(text, sep=","):
    """Split on sep at bracket depth 0."""
    parts, depth, cur = [], 0, []
    for ch in text:
        if ch in "([{": depth += 1
        elif ch in ")]}": depth -= 1
        if ch == sep and depth == 0:
            parts.append("".join(cur)); cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return [p.strip() for p in parts]


def find_relation(text):
    """Return (left, op, right) split at first top-level relation, else None."""
    depth = 0
    i = 0
    t = text.replace("≤", "<=").replace("≥", ">=").replace("≠", "!=")
    while i < len(t):
        ch = t[i]
        if ch in "([{": depth += 1
        elif ch in ")]}": depth -= 1
        elif depth == 0:
            for op in ("<=", ">=", "!=", "==", "<", ">", "="):
                if t.startswith(op, i):
                    return t[:i], op, t[i + len(op):]
        i += 1
    return None


def _num_guard(base, exp):
    try:
        if base.is_number and exp.is_number:
            b, e = float(base), float(exp)
            if abs(e) > 10000 or (abs(b) > 1 and e > 0 and e * abs(sp.log(abs(b), 10)) > 10000):
                raise CalcError("result too large (blocked)")
    except (TypeError, ValueError, OverflowError):
        pass


FUNCS = {
    "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "sec": sp.sec, "csc": sp.csc, "cot": sp.cot,
    "asin": sp.asin, "acos": sp.acos, "atan": sp.atan, "arcsin": sp.asin, "arccos": sp.acos,
    "arctan": sp.atan, "sinh": sp.sinh, "cosh": sp.cosh, "tanh": sp.tanh,
    "asinh": sp.asinh, "acosh": sp.acosh, "atanh": sp.atanh,
    "log": sp.log, "ln": sp.log, "log10": lambda x: sp.log(x, 10), "log2": lambda x: sp.log(x, 2),
    "sqrt": sp.sqrt, "exp": sp.exp, "abs": sp.Abs, "factorial": sp.factorial,
    "gamma": sp.gamma, "floor": sp.floor, "ceil": sp.ceiling, "sign": sp.sign,
    "re": sp.re, "im": sp.im, "arg": sp.arg, "conj": sp.conjugate, "conjugate": sp.conjugate,
    "min": sp.Min, "max": sp.Max, "gcd": sp.gcd, "lcm": sp.lcm,
}
CONSTS = {"pi": sp.pi, "tau": 2 * sp.pi, "e": sp.E, "inf": sp.oo, "infinity": sp.oo, "oo": sp.oo}
LONG_VARS = {"theta", "alpha", "beta", "gamma_", "phi", "psi", "omega", "lambda_"}
KNOWN_WORDS = set(FUNCS) | set(CONSTS) | {"deg", "of", "i", "x"}
_KNOWN_PREFIX = sorted(KNOWN_WORDS | LONG_VARS, key=len, reverse=True)

_ALLOWED = re.compile(r"""^[A-Za-z0-9\s+\-*/^%()=<>!,\[\]{}|.:]+$""")
_UNICODE_OK = "×÷·−–°π√²³∞≤≥≠"


class Tok:
    __slots__ = ("kind", "val", "start", "end")

    def __init__(self, kind, val, start, end):
        self.kind, self.val, self.start, self.end = kind, val, start, end

    def __repr__(self):
        return f"Tok({self.kind},{self.val!r})"


def _tokenize(text):
    toks, i, n = [], 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1; continue
        start = i
        if ch in "0123456789" or (ch == "." and i + 1 < n and text[i + 1] in "0123456789"):
            j = i
            while j < n and (text[j] in "0123456789" or text[j] == "."):
                j += 1
            toks.append(Tok("NUM", text[i:j], start, j)); i = j; continue
        if ch.isalpha() and ch.isascii():
            j = i
            while j < n and text[j].isalpha() and text[j].isascii():
                j += 1
            k = j
            if j - i == 1:  # x1, Y2 stay one name; sin2/factors handled as sin,2 is NOT wanted
                while k < n and text[k] in "0123456789":
                    k += 1
            if k > j:
                toks.append(Tok("NAME", text[i:k], start, k)); i = k; continue
            word, i = text[i:j], j
            # split glued words: sinx -> sin,x ; xy -> x,y ; keep known words whole
            k = 0
            while k < len(word):
                hit = next((w for w in _KNOWN_PREFIX if word.startswith(w, k)), None)
                if hit:
                    toks.append(Tok("NAME", hit, start + k, start + k + len(hit))); k += len(hit)
                else:
                    toks.append(Tok("NAME", word[k], start + k, start + k + 1)); k += 1
            # trailing digits join a single-letter name (x1, Y2) if no split happened oddly:
            continue
        if ch.isalpha():  # π etc.
            toks.append(Tok("NAME", "pi" if ch == "π" else ch, start, start + 1)); i += 1; continue
        two = text[i:i + 2]
        if two in ("**", "<=", ">=", "==", "!=", "->"):
            toks.append(Tok("OP", "^" if two == "**" else two, start, start + 2)); i += 2; continue
        mp = {"×": "*", "·": "*", "÷": "/", "−": "-", "–": "-", "°": "deg",
              "²": "sup2", "³": "sup3", "√": "sqrt", "∞": "infname", "≤": "<=", "≥": ">="}
        if ch in mp:
            v = mp[ch]
            kind = "NAME" if v in ("pi", "deg", "inf") else ("SUP" if v.startswith("sup") else "OP")
            toks.append(Tok(kind, v, start, start + 1)); i += 1; continue
        if ch in "+-*/^%(),[]{}|!<>=":
            kind = "OP" if ch not in "(),[]{}|" else ch
            toks.append(Tok(kind, ch, start, start + 1)); i += 1; continue
        raise CalcError(f"character not allowed: {ch!r}")
    toks.append(Tok("EOF", "", n, n))
    if len(toks) > _MAX_TOKENS:
        raise CalcError("input too long")
    return toks


def preprocess(text):
    text = text.strip()
    if len(text) > _MAX_LEN:
        raise CalcError("input too long")
    for ch in text:
        if not (ch.isalnum() or ch in _ALLOWED.pattern or ch in _UNICODE_OK or ch.isspace()):
            if ch not in " \t" and ord(ch) > 127 and ch not in _UNICODE_OK:
                raise CalcError(f"character not allowed: {ch!r}")
            if ord(ch) < 128 and not _ALLOWED.match(ch):
                raise CalcError(f"character not allowed: {ch!r}")
    text = re.sub(r"(?<=\d),(?=\d)", "", text)                      # 5,00,000 -> 500000
    text = re.sub(r"(\d)\s*[xX]\s*(\d)", r"\1*\2", text)            # 3 x 4 -> 3*4
    text = re.sub(r"(\d+)\s+(\d+)/(\d+)", r"((\1)+(\2)/(\3))", text)  # 2 1/2 mixed number
    return text


class Parser:
    def __init__(self, text, tight=False, specials=None):
        self.toks = _tokenize(preprocess(text))
        self.i = 0
        self.tight = tight            # implicit product binds tighter than / (2nd reading, §1.1)
        self.specials = specials or {}
        self.ambiguous = False

    # -- token helpers
    def peek(self, ahead=0):
        return self.toks[min(self.i + ahead, len(self.toks) - 1)]

    def next(self):
        t = self.toks[self.i]; self.i += 1; return t

    def expect(self, kind):
        t = self.next()
        if t.kind != kind:
            raise CalcError(f"expected {kind!r} but found {t.val!r}")
        return t

    def at_op(self, *vals):
        t = self.peek(); return t.kind == "OP" and t.val in vals

    def at_name(self, *vals):
        t = self.peek(); return t.kind == "NAME" and t.val in vals

    def _starts_primary(self, t):
        if t.kind in ("NUM", "(", "[", "{"):
            return True
        if t.kind == "OP" and t.val == "|":
            return True
        if t.kind == "NAME" and t.val not in ("of", "deg"):
            return True
        return False

    # -- grammar
    def parse(self):
        e = self.parse_expr()
        if self.peek().kind != "EOF":
            raise CalcError(f"unexpected {self.peek().val!r}")
        return e

    def parse_expr(self):
        left = self.parse_term()
        while self.at_op("+", "-"):
            op = self.next().val
            right = self.parse_term()
            left = left + right if op == "+" else left - right
        return left

    def parse_term(self):
        left = self.parse_of()
        while True:
            if self.at_op("*"):
                self.next(); left = left * self.parse_of()
            elif self.at_op("/"):
                slash = self.next()
                nxt = self.peek()
                if not self.tight and self._starts_primary(nxt) and nxt.start == slash.end:
                    self.ambiguous = True
                left = left / self.parse_of()
            elif self._starts_primary(self.peek()) and self.peek().val != "of":
                left = left * self.parse_of()
            else:
                break
        return left

    def parse_of(self):
        left = self.parse_unary()
        while self.at_name("of"):
            self.next(); left = left * self.parse_unary()
        if self.tight:
            while self._starts_primary(self.peek()):
                left = left * self.parse_unary()
        return left

    def parse_unary(self):
        if self.at_op("-"):
            self.next(); return -self.parse_unary()
        if self.at_op("+"):
            self.next(); return self.parse_unary()
        return self.parse_power()

    def parse_power(self):
        base = self.parse_postfix()
        if self.at_op("^"):
            self.next()
            exp = self.parse_unary()
            _num_guard(base, exp)
            return base ** exp
        return base

    def parse_postfix(self):
        val = self.parse_primary()
        while True:
            t = self.peek()
            if t.kind == "OP" and t.val == "!":
                self.next()
                if val.is_number and val.is_Integer and abs(int(val)) > _MAX_FACTORIAL:
                    raise CalcError("factorial too large (blocked)")
                val = sp.factorial(val)
            elif t.kind == "OP" and t.val == "%":
                self.next(); val = val / 100
            elif t.kind == "SUP":
                self.next(); val = val ** int(t.val[-1])
            elif t.kind == "NAME" and t.val == "deg" or (t.kind == "OP" and t.val == "deg"):
                self.next(); val = val * sp.pi / 180
            else:
                break
        return val

    def _func_arg(self):
        # sin 2x -> sin(2x): juxtaposition chain, stops at a following function/+/-/,/)/rel
        arg = self.parse_of()
        while True:
            t = self.peek()
            if t.kind == "NAME" and t.val in FUNCS:
                break
            if self._starts_primary(t) and t.val != "of":
                arg = arg * self.parse_unary()
            else:
                break
        return arg

    def parse_primary(self):
        t = self.next()
        if t.kind == "NUM":
            s = t.val
            return sp.Rational(s) if "." not in s else sp.Rational(sp.Float(s)).limit_denominator(10**12) \
                if False else _decimal(s)
        if t.kind in ("(", "[", "{"):
            close = {"(": ")", "[": "]", "{": "}"}[t.kind]
            e = self.parse_expr()
            self.expect(close)
            return e
        if t.kind == "|" or (t.kind == "OP" and t.val == "|"):
            e = self.parse_expr()
            self.expect("|")
            return sp.Abs(e)
        if t.kind == "OP" and t.val == "sqrt":
            return sp.sqrt(self.parse_postfix())
        if t.kind == "NAME":
            name = t.val
            if name in self.specials:
                return self.specials[name]
            if name in FUNCS:
                f = FUNCS[name]
                if self.peek().kind == "(":
                    self.next()
                    args = [self.parse_expr()]
                    while self.peek().kind == ",":
                        self.next(); args.append(self.parse_expr())
                    self.expect(")")
                    try:
                        return f(*args)
                    except TypeError:
                        raise CalcError(f"{name} takes a different number of inputs")
                power = None  # sin²x / sin^2x: the power comes before the argument
                if self.peek().kind == "SUP":
                    power = int(self.next().val[-1])
                elif self.at_op("^"):
                    self.next()
                    t2 = self.peek()
                    if t2.kind == "NUM":
                        self.next(); power = _decimal(t2.val) if "." in t2.val else sp.Integer(t2.val)
                    elif t2.kind == "(":
                        self.next(); power = self.parse_expr(); self.expect(")")
                    else:
                        power = self.parse_postfix()
                arg = self._func_arg()
                val = f(arg)
                if power is None and self.peek().kind == "SUP":
                    power = int(self.next().val[-1])
                return val ** power if power else val
            if name == "sin2":  # unreachable placeholder kept out of tokenizer alphabet
                raise CalcError("bad function")
            if name in CONSTS and name != "e":
                return CONSTS[name]
            if name == "i" and "i" not in self.specials:
                return sp.I
            if name == "e" and "e" not in self.specials:
                return sp.E
            if name in ("of", "deg"):
                raise CalcError(f"unexpected {name!r}")
            if len(name) == 1 or name in LONG_VARS or re.fullmatch(r"[A-Za-z]\d+", name):
                return symbol(name)
            # unknown glued letters -> product of letters
            val = symbol(name[0])
            for c in name[1:]:
                val = val * symbol(c)
            return val
        raise CalcError(f"unexpected {t.val!r}")


def _decimal(s):
    if s.startswith("."):
        s = "0" + s
    if s.endswith("."):
        s += "0"
    return sp.Rational(s)


def parse_expr(text, tight=False, specials=None):
    return Parser(text, tight=tight, specials=specials).parse()


def parse_with_parser(text, tight=False, specials=None):
    p = Parser(text, tight=tight, specials=specials)
    return p.parse(), p


# ---------------- formatting ----------------

def fmt(expr):
    if isinstance(expr, str):
        return expr
    if isinstance(expr, sp.MatrixBase):
        rows = []
        for r in range(expr.rows):
            rows.append("[" + ", ".join(fmt(expr[r, c]) for c in range(expr.cols)) + "]")
        return "[" + ", ".join(rows) + "]" if expr.rows > 1 else "[" + ", ".join(rows) + "]"
    if isinstance(expr, sp.Rational) and not isinstance(expr, sp.Integer):
        return f"{int(expr.p)}/{int(expr.q)}"
    if isinstance(expr, sp.Float):
        return ("% .10g" % float(expr)).strip() if abs(float(expr)) >= 1e-10 else str(expr)
    s = str(expr).replace("**", "^").replace("*", "")
    s = re.sub(r"(?<![A-Za-z])I(?![A-Za-z])", "i", s)
    return s


def _approx(expr, sig=6):
    try:
        v = complex(sp.N(expr))
    except Exception:
        return None
    if v.imag == 0:
        return float(v.real)
    return v


def fmt_with_approx(expr, sig=6):
    s = fmt(expr)
    if isinstance(expr, sp.Integer):
        return s
    if isinstance(expr, sp.Rational):  # fraction; decimal only if it does not terminate
        d = int(expr.q)
        while d % 2 == 0: d //= 2
        while d % 5 == 0: d //= 5
        if d == 1:
            return s
        return f"{s}, about {float(expr):.{sig}g}"
    if getattr(expr, "is_number", False):
        v = _approx(expr)
        if isinstance(v, float):
            a = f"{v:.{sig}g}"
            if a != s:
                return f"{s}, about {a}"
    return s


def excluded_values(expr, var=None):
    """Values where original denominators vanish, e.g. 'x ≠ 1' (§1.1)."""
    try:
        # original denominators, before cancelling (sums: lcm of term denominators)
        if isinstance(expr, sp.Add):
            dens = [sp.fraction(t)[1] for t in sp.Add.make_args(expr)]
            den = dens[0]
            for d in dens[1:]:
                den = sp.lcm(den, d)
        else:
            num, den = sp.fraction(expr)
    except Exception:
        return ""
    if den == 1:
        return ""
    syms = sorted(den.free_symbols, key=lambda s: s.name) if var is None else [var]
    bad = []
    for v in syms:
        for r in sp.solve(sp.Eq(den, 0), v, dict=True):
            bad.append(f"{v.name} ≠ {fmt(r[v])}")
    return ", where " + " and ".join(bad) if bad else ""
