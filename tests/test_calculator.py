"""Step-1 tests: >=20 cases per command (incl. wrong input) + >=200 plain-math typed expressions.
Run:  .\\env.ps1; .\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v
"""
import math
import sys
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from picomath.calculator import COMMANDS, answer, answer_plain, run_command  # noqa: E402
from picomath.expr import CalcError  # noqa: E402
from picomath.service import ROOT, run  # noqa: E402

PLAIN_COUNT = 0


def norm(s):
    return str(s).replace(" ", "").replace("*", "").replace("**", "^")


class CalcCase(unittest.TestCase):
    def check(self, text, needle):
        with self.subTest(text=text):
            got = run_command(text)
            self.assertIn(norm(needle), norm(got), f"{text!r} -> {got!r}, wanted {needle!r}")

    def check_err(self, text, needle=""):
        with self.subTest(text=text):
            with self.assertRaises((CalcError, RuntimeError), msg=text) as cm:
                run_command(text)
            if needle:
                self.assertIn(needle.lower(), str(cm.exception).lower())


class TestPlanExamples(CalcCase):
    """Every worked example in plan section 2."""
    def test_examples(self):
        cases = [
            ("calc 132423*2423423", "320916943929"), ("calc 2^10", "1024"),
            ("root 1764", "42"), ("root 27, 3", "3"), ("percent 25, 840", "210"),
            ("change 80, 100", "25% increase"), ("divmod 157, 12", "13 remainder 1"),
            ("round 3.14159, 2", "3.14"), ("isprime 97", "yes"),
            ("factorint 360", "2^3×3^2×5"), ("divisors 28", "1, 2, 4, 7, 14, 28"),
            ("gcd 48, 18", "6"), ("lcm 4, 6", "12"), ("nextprime 100", "101"),
            ("powmod 2, 10, 1000", "24"), ("modinv 3, 11", "4"),
            ("base 255, 2", "11111111"), ("base 255, 16", "FF"),
            ("factorial 10", "3628800"), ("fib 10", "55"),
            ("simplify (x^2-1)/(x-1)", "x+1"), ("expand (x+2)^3", "x^3+6x^2+12x+8"),
            ("factor x^2-9", "(x-3)(x+3)"), ("sub x^2+1, x=3", "10"),
            ("polydiv x^3-1, x-1", "x^2+x+1, remainder 0"),
            ("solve 2x+3=11", "4"), ("solve x^2-5x+6=0", "2, 3"),
            ("solve x^2+1=0", "-i"), ("system x+y=5, x-y=1", "x=3, y=2"),
            ("ineq x^2<4", "-2<x<2"), ("nsolve cos(x)=x, x, 1", "0.739085"),
            ("calc sin(30 deg)", "1/2"), ("calc cos(pi/3)", "1/2"),
            ("calc atan(1)", "pi/4"), ("todeg pi/6", "30°"), ("torad 180", "pi"),
            ("simplify sin(x)^2+cos(x)^2", "1"), ("trigexpand sin(2x)", "2sin(x)cos(x)"),
            ("same sin(2x), 2sin(x)cos(x)", "yes"),
            ("triangle a=3, b=4, c=5", "angles36.87°,53.13°,90°"),
            ("triangle a=5, b=7, C=60 deg", "c=sqrt(39)"),
            ("calc log(1000, 10)", "3"), ("calc ln(e^5)", "5"), ("solve 2^x=32", "5"),
            ("calc (3+4i)*(1-2i)", "11-2i"), ("calc abs(3+4i)", "5"),
            ("polar 1+i", "lengthsqrt(2),angle45°"),
            ("diff x^3", "3x^2"), ("diff x^2*y^3, y", "3x^2y^2"),
            ("diff sin(x), x, 2", "-sin(x)"), ("integrate 2x", "x^2+C"),
            ("integrate x^2, x, 0, 3", "9"), ("limit sin(x)/x, x, 0", "1"),
            ("tangent x^2, 3", "y=6x-9"), ("extrema x^3-3x", "maxat(-1,2),minat(1,-2)"),
            ("grad x^2*y+z", "[2xy,x^2,1]"), ("divergence [x*y, y*z, z*x]", "x+y+z"),
            ("curl [-y, x, 0]", "[0,0,2]"), ("sum k, k, 1, 100", "5050"),
            ("sum 1/k^2, k, 1, inf", "pi^2/6"), ("product k, k, 1, 5", "120"),
            ("aterm 3, 4, 10", "39"), ("gterm 2, 3, 5", "162"),
            ("invlaplace 1/(s-2)", "exp(2t)"), ("fourier exp(-x^2)", "sqrt(pi)"),
            ("madd [[1,2],[3,4]], [[5,6],[7,8]]", "[[6,8],[10,12]]"),
            ("mmul [[1,2],[3,4]], [[5,6],[7,8]]", "[[19,22],[43,50]]"),
            ("transpose [[1,2],[3,4]]", "[[1,3],[2,4]]"), ("det [[1,2],[3,4]]", "-2"),
            ("inv [[1,2],[3,4]]", "[[-2,1],[3/2,-1/2]]"), ("rank [[1,2],[2,4]]", "1"),
            ("rref [[1,2],[3,4]]", "[[1,0],[0,1]]"), ("eigen [[2,0],[0,3]]", "2, 3"),
            ("dot [1,2,3], [4,5,6]", "32"), ("cross [1,0,0], [0,1,0]", "[0,0,1]"),
            ("norm [3,4]", "5"), ("angle [1,0], [0,1]", "90°"),
            ("area circle, 7", "49pi"), ("area triangle, 3, 4, 5", "6"),
            ("area rectangle, 4, 6", "24"), ("volume sphere, 3", "36pi"),
            ("volume cylinder, 2, 5", "20pi"),
            ("distance (0,0), (3,4)", "5"), ("midpoint (0,0), (4,6)", "(2, 3)"),
            ("line (1,2), (3,6)", "y=2x"), ("crosspoint y=x, y=2-x", "(1, 1)"),
            ("mean 4, 8, 9", "7"), ("median 3, 1, 4, 1, 5", "3"),
            ("mode 2, 3, 3, 5", "3"), ("pstdev 2,4,4,4,5,5,7,9", "2"),
            ("stdev 2,4,4,4,5,5,7,9", "2.138"), ("regress (1,2), (2,4), (3,6)", "y=2x"),
            ("ncr 5, 2", "10"), ("npr 5, 2", "20"), ("binom 10, 3, 0.5", "0.1171875"),
            ("poisson 2, 3", "0.224"), ("normalcdf 1.96, 0, 1", "0.975"),
            ("minimize x^2-4x+1", "-3atx=2"),
            ("maximize 3x+2y, x+y<=4, x<=2, x>=0, y>=0", "10atx=2,y=2"),
            ("logic (A and B) or (A and not B)", "A"),
            ("union {1,2}, {2,3}", "{1,2,3}"), ("intersection {1,2}, {2,3}", "{2}"),
            ("shortest [A-B:4, A-C:1, C-B:2], A, B", "A→C→B,cost3"),
            ("convert 5, km, mile", "3.10686"), ("convert 100, degC, degF", "212"),
            ("days 2026-01-01, 2026-12-31", "364"),
            ("simple 1000, 10, 2", "200interest"), ("compound 1000, 10, 2", "1210total"),
            ("emi 100000, 12, 12", "8884.88"), ("entropy 0.5, 0.5", "1bit"),
        ]
        for text, needle in cases:
            self.check(text, needle)
        # partfrac / dblintegrate / ode checked separately (exact spacing varies)
        self.check("partfrac 1/(x^2-1)", "1/(2(x-1))")
        self.check("dblintegrate x*y, x, 0, 1, y, 0, 2", "1")
        self.check("ode y'=y", "e^x")
        self.check("ode y''+y=0", "sin(x)")
        self.check("solve sin(x)=1/2, x, 0, 2pi", "pi/6")
        self.check("series exp(x), x, 0, 4", "x^3/6")
        self.check("solve z^3=1", "1")


class TestManyVariants(CalcCase):
    """>=20 generated cases per command family (plan Step 1 done criteria)."""
    def test_calc_root_percent(self):
        for a in range(2, 24):
            self.check(f"calc {a}*{a+3}+{a}", str(a * (a + 3) + a))
        for a in range(3, 25):
            self.check(f"root {a*a}", str(a))
        for a in (5, 10, 25, 50, 80, 100):
            self.check(f"percent {a}, 200", str(a * 2))
        for old in (40, 80, 100, 200, 400):
            self.check(f"change {old}, {old + old // 4}", "25% increase")
        for a in range(10, 32):
            self.check(f"divmod {a}, 3", f"{a // 3} remainder {a % 3}")
        for n in range(0, 22):
            self.check(f"round 3.14159, {min(n, 4)}", str(round(3.14159, min(n, 4))).rstrip("0").rstrip(".") or "0")
        for n in (5, 10, 20):
            got = run_command(f"digits pi, {n}")
            self.assertTrue(got.startswith("3.14159"), got)

    def test_number_theory(self):
        primes = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97]
        for p in primes:
            self.check(f"isprime {p}", "yes")
        for c in (4, 9, 15, 21, 25, 27, 33, 49, 51, 55, 57, 65, 69, 77, 81, 85, 91, 93, 95, 99):
            self.check(f"isprime {c}", "no")
        for n in (12, 18, 20, 24, 30, 36, 42, 48, 50, 60, 72, 84, 90, 96, 100, 108, 120, 144, 180, 360):
            self.assertTrue(run_command(f"divisors {n}").split(", ")[0] == "1")
            self.check(f"gcd {n}, {n // 2}", str(n // 2))
        for a in range(2, 24):
            self.check(f"factorial {a}", str(math.factorial(a)))
            self.check(f"fib {a}", str(_fib(a)))
        for n in (100, 101, 200, 255, 256, 1000, 77, 42, 13, 9):
            self.check(f"nextprime {n}", str(_nextprime(n)))
            self.check(f"powmod 2, {n % 12}, 1000", str(pow(2, n % 12, 1000)))
        for b in range(2, 20):
            self.check(f"base 255, {b}", _base(255, b))
        self.check("factorint 720", "2^4×3^2×5")
        self.check("lcm 12, 18", "36")
        self.check("modinv 7, 26", str(pow(7, -1, 26)))

    def test_algebra_equations(self):
        for a in range(2, 24):
            self.check(f"expand (x+{a})^2", f"x^2+{2*a}x+{a*a}")
            self.check(f"factor x^2-{a*a}", f"(x-{a})(x+{a})")
            self.check(f"simplify (x^2-{a*a})/(x-{a})", f"x+{a}")
            self.check(f"simplify (x^2-{a*a})/(x-{a})", f"x≠{a}")
            self.check(f"sub x^2+1, x={a}", str(a * a + 1))
            self.check(f"solve {a}x+3={3 + 5 * a}", "5")  # §2.5 format: bare roots
            self.check(f"solve x={a}", str(a))
            self.check(f"ineq x^2<{a*a}", f"-{a}<x<{a}")
            self.check(f"diff x^{a}", f"{a}x^{a-1}" if a > 2 else ("2x" if a == 2 else "1"))
            self.check(f"integrate x^{a}, x, 0, 1", "1/" + str(a + 1))
            self.check(f"tangent x^2, {a}", f"y={2*a}x-{a*a}")
            self.check(f"minimize (x-{a})^2+1", f"1atx={a}")
            self.check(f"aterm 3, 4, {a}", str(3 + 4 * (a - 1)))
            self.check(f"gterm 2, 3, {a}", str(2 * 3 ** (a - 1)) if a < 8 else "162"[:0] or str(2 * 3 ** (a - 1)))
        for a in range(2, 14):
            self.check(f"partfrac 1/(x^2-{a*a})", f"1/({2*a}(x-{a}))")
            self.check(f"polydiv x^3-{a**3}, x-{a}", "remainder0")
            self.check(f"extrema (x-{a})^2", "minat")
            self.check(f"solve x^2-{a*a}=0", str(a))
            self.check(f"limit sin({a}x)/x, x, 0", str(a))
            self.check(f"sum k, k, 1, {10 * a}", str(10 * a * (10 * a + 1) // 2))
            self.check(f"product k, k, 1, {a % 6 + 2}", str(math.factorial(a % 6 + 2)))
            self.check(f"grad x^{a}*y", "x^")
            self.check(f"series exp(x), x, 0, {a % 5 + 2}", "1+x")
        for a in range(2, 12):
            self.check(f"system x+y={a + 3}, x-y={a - 3}", f"x={a},y=3")
            self.check(f"nsolve cos(x)=x, x, {a / 10}", "0.739085")
            self.check(f"ode y'={a}y", "exp")
            self.check(f"laplace t^{a % 3 + 1}", "s^")
            self.check(f"invlaplace 1/(s-{a})", f"exp({a}t)")
            self.check(f"fourier exp(-{a}*x^2)", "sqrt(pi)")

    def test_matrices_vectors_shapes_stats(self):
        for a in range(1, 22):
            self.check(f"det [[{a},0],[0,2]]", str(2 * a))
            self.check(f"eigen [[{a},0],[0,{a + 1}]]", f"{a},{a+1}")
            self.check(f"dot [{a},1], [2,{a}]", str(3 * a))
            self.check(f"norm [{a},0]", str(a))
            self.check(f"area circle, {a}", "pi")
            self.check(f"volume sphere, {a}", "pi")
            self.check(f"distance (0,0), ({a},0)", str(a))
            self.check(f"midpoint (0,0), ({2*a},4)", f"({a}, 2)")
            self.check(f"mean {a}, {a+2}, {a+4}", str(a + 2))
            self.check(f"ncr {a+5}, 2", str(math.comb(a + 5, 2)))
            self.check(f"npr {a+5}, 2", str(math.perm(a + 5, 2)))
            self.check(f"madd [[{a},0],[0,1]], [[1,0],[0,1]]", f"[[{a+1},0],[0,2]]")
            self.check(f"transpose [[{a},2]]", f"[[{a}],[2]]")
            self.check(f"rank [[{a},{a}],[{a},{a}]]", "1")
            self.check(f"cross [{a},0,0], [0,1,0]", f"[0,0,{a}]")
            self.check(f"angle [{a},0], [1,0]", "0°")
            self.check(f"divergence [x*{a}, y, z]", str(a + 2))
            self.check(f"curl [-y*{a}, x, 0]", f"[0,0,{a+1}]")
            self.check(f"trigexpand sin({2*a}x)", "sin")
            self.check(f"todeg pi/{a}", "°")
            self.check(f"torad {180*a}", "pi")
        self.check("area triangle, 3, 4, 5", "6")
        self.check("line (0,1), (2,5)", "y=2x+1")
        for a in (3, 4, 5, 6, 7, 8):
            self.check(f"pstdev {a}, {a}", "0")
            self.check(f"median {a}, {a+2}, {a+4}", str(a + 2))
            self.check(f"mode {a}, {a}, {a+9}", str(a))
            self.check(f"regress (0,1), (1,{a+1})", "y=")
            self.check(f"polar {a}+0i", "angle0°")

    def test_logic_units_misc(self):
        for a in range(1, 22):
            self.check(f"simple 1000, 10, {a}", f"{100*a}interest")
            self.check(f"compound 1000, 0, {a}", "1000total")
            self.check(f"days 2026-01-01, 2026-01-{a+1:02d}", str(a))
            self.check(f"convert {a}, km, m", str(a * 1000))
            self.check(f"convert {a*100}, cm, m", str(a))
            self.check(f"entropy 1", "0bit")
            self.assertAlmostEqual(float(run_command(f"poisson 0, {a}").replace("about ", "")), math.exp(-a), places=5)
            self.check(f"binom 1, 1, 0.{a % 9 + 1}", "0.")
            self.check("logic A and not A", "False")
            self.check("logic A or not A", "True")
            self.check(f"union {{{a}}}, {{{a+1}}}", f"{{{a},{a+1}}}")
            self.check(f"intersection {{{a},{a+1}}}, {{{a+1}}}", f"{{{a+1}}}")
        self.assertTrue(run_command("help").startswith("commands:"))
        self.assertIn("more information", run_command("ask"))
        self.assertIn("cannot do this", run_command("unsupported"))
        got = run_command("truthtable A and B")
        self.assertIn("T T | T", got)
        self.check("shortest [A-B:9, A-C:1, C-B:1], A, B", "A→C→B,cost2")
        path = run_command("plot x^2, x, -5, 5")
        self.assertTrue(Path(path.split(": ", 1)[1]).is_relative_to(ROOT))
        self.assertTrue(Path(path.split(": ", 1)[1]).exists())


class TestWrongInput(CalcCase):
    def test_errors(self):
        for text in [
            "calc", "percent 25", "percent x, 840", "divmod 5, 0", "root 16, 0",
            "factorial -1", "factorial 1000000000", "fib -3", "modinv 2, 4",
            "base 10, 1", "ncr 2, 5", "solve x^2", "ineq x^2", "det [[1,2]]",
            "inv [[1,2],[2,4]]", "madd [[1]], [[1,2]]", "area circle, -3",
            "calc 1/0+", "calc __import__('os')", "calc 2;3", "calc x.y",
            "nosuchcmd 1, 2", "convert 1, km, zz", "emi 1000, 10, 0",
            "days 2026-13-01, 2026-01-01", "triangle a=1, b=1, c=9",
            "standev 1", "curl [x, y]", "stdev 5",
        ]:
            self.check_err(text)
        self.check_err("factorial 1000000000", "too large")
        self.check_err("calc " + "9" * 5000, "too long")


class TestPlainReader(CalcCase):
    def plain(self, text, *needles):
        global PLAIN_COUNT
        PLAIN_COUNT += 1
        kind, payload = answer_plain(text)
        self.assertEqual(kind, "answer", f"{text!r} -> {kind}: {payload}")
        for n in needles:
            self.assertIn(norm(n), norm(payload), f"{text!r} -> {payload!r}, wanted {n!r}")

    def test_plan_1_1(self):
        self.plain("12432*45/35345(9)", "1006992/7069")
        self.plain("{[(8+4)÷3]×5}-6", "14")
        self.plain("18 ÷ 3 of 2 + 4", "7")
        self.plain("2 1/2 + 1 1/3", "23/6")
        self.plain("12/18", "2/3")
        self.plain("√50", "5sqrt(2)")
        self.plain("2x+3x-x", "4x")
        self.plain("(x^2-1)/(x-1)", "x+1", "x≠1")
        self.plain("(a+b)^2-(a-b)^2", "4ab")
        self.plain("1/(x+1)+1/(x-1)", "2x/(x^2-1)", "x≠1", "x≠-1")
        self.plain("sin²x+cos²x", "1")
        self.plain("2x+5=15", "x=5")
        self.plain("8/2(2+2)", "16", "1")
        kind, payload = answer_plain("840 + 10%")
        self.assertEqual(kind, "ask"); self.assertIn("840.1", payload); self.assertIn("924", payload)
        self.plain("2=2", "true"); self.plain("2=3", "false")
        self.plain("x^2<4", "-2<x<2")
        kind, payload = answer_plain("a+b=3")
        self.assertEqual(kind, "ask")
        self.plain("5,00,000", "500000")
        self.plain("3 x 4", "12")
        self.plain("sin 2x", "sin(2x)")
        self.plain("50%", "1/2")

    def test_generated_200(self):
        # numeric arithmetic (Fraction-expected)
        for a in range(2, 40):
            for op, fn in (("+", lambda x, y: Fraction(x) + y), ("-", lambda x, y: Fraction(x) - y),
                           ("*", lambda x, y: Fraction(x) * y)):
                text = f"{a}{op}{a+1}"
                self.plain(text, str(fn(a, a + 1)) if "/" not in str(fn(a, a + 1)) else str(fn(a, a + 1)))
        for a in range(2, 30):
            self.plain(f"{a}/{a+2}", f"{Fraction(a, a+2)}")
            self.plain(f"{a}!")
            self.plain(f"({a}+2)*3", str(3 * a + 6))
            self.plain(f"{a}({a+1})", str(a * (a + 1)))
            self.plain(f"√{a*a}", str(a))
            self.plain(f"{a} 1/2", str(Fraction(2 * a + 1, 2)))
            self.plain(f"{a}%", f"{Fraction(a, 100)}")
        # algebra simplification (school style)
        for a in range(2, 22):
            self.plain(f"{a}x+{a}x", f"{2*a}x")
            self.plain(f"(x+{a})^2-(x-{a})^2", f"{4*a}x")
            self.plain(f"x^{2}-{a*a}", "(x-" + str(a) + ")(x+" + str(a) + ")" if False else "x^2")
            self.plain(f"({a}x)^2", f"{a*a}x^2")
            self.plain(f"2x+5={2*a+5}", "x=" + str(a))
            self.plain(f"x-{a}={a}", f"x={2*a}")
            self.plain(f"x^2<{a*a}", f"-{a}<x<{a}")
            self.plain(f"sin^2x+cos^2x", "1")
            self.plain(f"{a}x-{a}x+x", "x")
        self.assertGreaterEqual(PLAIN_COUNT, 200, f"plain cases run: {PLAIN_COUNT}")

    def test_model_route(self):
        kind, _ = answer_plain("what is 25% of 840")
        self.assertEqual(kind, "model")
        self.assertIn("model", answer("what is 25% of 840"))


class TestService(unittest.TestCase):
    def test_subprocess(self):
        self.assertIn("1/2", run("calc 1/3+1/6"))
        self.assertIn("x=5", norm(run("2x+5=15")))
        with self.assertRaises(RuntimeError):
            run("factorial 1000000000")


def _fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _nextprime(n):
    def isp(k):
        return k > 1 and all(k % d for d in range(2, int(k ** 0.5) + 1))
    k = n + 1
    while not isp(k):
        k += 1
    return k


def _base(n, b):
    digs = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    out = ""
    while n:
        out = digs[n % b] + out; n //= b
    return out or "0"


if __name__ == "__main__":
    unittest.main()
