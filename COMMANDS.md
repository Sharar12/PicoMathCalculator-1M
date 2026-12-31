# PicoMath Commands — how to write them

Three ways to ask, matching plan §1.1:

| You type | How it's handled |
|---|---|
| A fixed command (below) | straight to the math tool |
| Plain math (no command word, only known functions/names/letters) | rule-based reader → math tool |
| A worded request like `what is 25% of 840` | the trained model → command → math tool |

Run the calculator from a terminal:

```
.\env.ps1
.\.venv\Scripts\python.exe -m picomath "percent 25, 840"
```

or demo the trained model (worded requests) with `demo.py` in PyCharm.

## Writing rules for commands

- Shape: `command arg1, arg2, arg3` — commas separate inputs.
- Commas inside `( ) [ ] { }` belong to that part (points, matrices, sets).
- Write numbers without commas in commands: `1000000` (in plain math, commas inside numbers are ignored: `5,00,000` → `500000`).
- `^` is power, `*` is multiply, and stuck-together means multiply: `2x` = 2·x.
- `pi`, `e`, `i`, `inf` are known names. Angles are radians unless you write `deg`.
- If no variable is named, `x` is used (or the only letter present).

---

## Arithmetic

| Type this | Answer |
|---|---|
| `calc 132423*2423423` | 320916943929 |
| `calc 1/3 + 1/6` | 1/2 |
| `calc 2^10` | 1024 |
| `root 1764` | 42 |
| `root 27, 3` | 3 |
| `percent 25, 840` | 210 |
| `change 80, 100` | 25% increase |
| `divmod 157, 12` | 13 remainder 1 |
| `round 3.14159, 2` | 3.14 |
| `digits pi, 20` | 3.14159265358979323846 |

## Number theory

| Type this | Answer |
|---|---|
| `isprime 97` | yes |
| `factorint 360` | 2^3 × 3^2 × 5 |
| `divisors 28` | 1, 2, 4, 7, 14, 28 |
| `gcd 48, 18` | 6 |
| `lcm 4, 6` | 12 |
| `nextprime 100` | 101 |
| `powmod 2, 10, 1000` | 24 |
| `modinv 3, 11` | 4 |
| `base 255, 2` | 11111111 |
| `base 255, 16` | FF |
| `factorial 10` | 3628800 |
| `fib 10` | 55 |

## Algebra

| Type this | Answer |
|---|---|
| `simplify (x^2-1)/(x-1)` | x + 1 |
| `expand (x+2)^3` | x^3 + 6x^2 + 12x + 8 |
| `factor x^2-9` | (x-3)(x+3) |
| `partfrac 1/(x^2-1)` | 1/(2(x-1)) - 1/(2(x+1)) |
| `sub x^2+1, x=3` | 10 |
| `polydiv x^3-1, x-1` | x^2 + x + 1, remainder 0 |

## Equations and inequalities

| Type this | Answer |
|---|---|
| `solve 2x+3=11` | 4 |
| `solve x^2-5x+6=0` | 2, 3 |
| `solve x^2+1=0` | -i, i |
| `solve 2^x=32` | 5 |
| `solve z^3=1` | 1, -1/2 ± (sqrt(3)/2)i |
| `solve sin(x)=1/2, x, 0, 2pi` | pi/6, 5pi/6 |
| `system x+y=5, x-y=1` | x = 3, y = 2 |
| `ineq x^2<4` | -2 < x < 2 |
| `nsolve cos(x)=x, x, 1` | about 0.739085 |

## Trigonometry, logs, complex

| Type this | Answer |
|---|---|
| `calc sin(30 deg)` | 1/2 |
| `calc cos(pi/3)` | 1/2 |
| `calc atan(1)` | pi/4 |
| `calc sinh(0)` | 0 |
| `calc log(1000, 10)` | 3 |
| `calc ln(e^5)` | 5 |
| `todeg pi/6` | 30° |
| `torad 180` | pi |
| `simplify sin(x)^2+cos(x)^2` | 1 |
| `trigexpand sin(2x)` | 2 sin(x) cos(x) |
| `same sin(2x), 2sin(x)cos(x)` | yes |
| `triangle a=3, b=4, c=5` | angles 36.87°, 53.13°, 90° |
| `triangle a=5, b=7, C=60 deg` | c = sqrt(39), about 6.245 |
| `calc (3+4i)*(1-2i)` | 11 - 2i |
| `calc abs(3+4i)` | 5 |
| `polar 1+i` | length sqrt(2), angle 45° |

## Calculus and vector calculus

| Type this | Answer |
|---|---|
| `diff x^3` | 3x^2 |
| `diff x^2*y^3, y` | 3x^2y^2 |
| `diff sin(x), x, 2` | -sin(x) |
| `integrate 2x` | x^2 + C |
| `integrate x^2, x, 0, 3` | 9 |
| `limit sin(x)/x, x, 0` | 1 |
| `series exp(x), x, 0, 4` | 1 + x + x^2/2 + x^3/6 + ... |
| `tangent x^2, 3` | y = 6x - 9 |
| `extrema x^3-3x` | max at (-1, 2), min at (1, -2) |
| `grad x^2*y+z` | [2xy, x^2, 1] |
| `divergence [x*y, y*z, z*x]` | x + y + z |
| `curl [-y, x, 0]` | [0, 0, 2] |
| `dblintegrate x*y, x, 0, 1, y, 0, 2` | 1 |

## Differential equations, sums, transforms

| Type this | Answer |
|---|---|
| `ode y'=y` | y = C e^x |
| `ode y'=2x, y(0)=1` | y = x^2 + 1 |
| `ode y''+y=0` | y = C sin(x) + C2 cos(x) |
| `sum k, k, 1, 100` | 5050 |
| `sum 1/k^2, k, 1, inf` | pi^2/6 |
| `product k, k, 1, 5` | 120 |
| `aterm 3, 4, 10` | 39 |
| `gterm 2, 3, 5` | 162 |
| `laplace t` | 1/s^2 |
| `invlaplace 1/(s-2)` | e^(2t) |
| `fourier exp(-x^2)` | sqrt(pi) e^(-pi^2 k^2) |

`aterm` = first term, step, position. `gterm` = first term, ratio, position.

## Matrices and vectors

| Type this | Answer |
|---|---|
| `madd [[1,2],[3,4]], [[5,6],[7,8]]` | [[6,8],[10,12]] |
| `mmul [[1,2],[3,4]], [[5,6],[7,8]]` | [[19,22],[43,50]] |
| `transpose [[1,2],[3,4]]` | [[1,3],[2,4]] |
| `det [[1,2],[3,4]]` | -2 |
| `inv [[1,2],[3,4]]` | [[-2,1],[3/2,-1/2]] |
| `rank [[1,2],[2,4]]` | 1 |
| `rref [[1,2],[3,4]]` | [[1,0],[0,1]] |
| `eigen [[2,0],[0,3]]` | 2, 3 |
| `dot [1,2,3], [4,5,6]` | 32 |
| `cross [1,0,0], [0,1,0]` | [0,0,1] |
| `norm [3,4]` | 5 |
| `angle [1,0], [0,1]` | 90° |

## Shapes and coordinate geometry

| Type this | Answer |
|---|---|
| `area circle, 7` | 49pi, about 153.94 |
| `area triangle, 3, 4, 5` | 6 |
| `area rectangle, 4, 6` | 24 |
| `volume sphere, 3` | 36pi, about 113.10 |
| `volume cylinder, 2, 5` | 20pi, about 62.83 |
| `distance (0,0), (3,4)` | 5 |
| `midpoint (0,0), (4,6)` | (2, 3) |
| `line (1,2), (3,6)` | y = 2x |
| `crosspoint y=x, y=2-x` | (1, 1) |

`volume cylinder` takes radius, then height.

## Statistics and probability

| Type this | Answer |
|---|---|
| `mean 4, 8, 9` | 7 |
| `median 3, 1, 4, 1, 5` | 3 |
| `mode 2, 3, 3, 5` | 3 |
| `pstdev 2,4,4,4,5,5,7,9` | 2 |
| `stdev 2,4,4,4,5,5,7,9` | about 2.138 |
| `regress (1,2), (2,4), (3,6)` | y = 2x |
| `ncr 5, 2` | 10 |
| `npr 5, 2` | 20 |
| `binom 10, 3, 0.5` | 0.1171875 |
| `poisson 2, 3` | about 0.224 |
| `normalcdf 1.96, 0, 1` | about 0.975 |

`pstdev` = whole group, `stdev` = sample. `binom` = tries, wins, chance. `poisson` = count, average. `normalcdf` = value, mean, spread.

## Optimization and numerical

| Type this | Answer |
|---|---|
| `minimize x^2-4x+1` | -3 at x = 2 |
| `maximize 3x+2y, x+y<=4, x<=2, x>=0, y>=0` | 10 at x = 2, y = 2 |
| `nintegrate exp(-x^2), x, 0, 1` | about 0.746824 |

## Logic, sets, graphs

| Type this | Answer |
|---|---|
| `logic (A and B) or (A and not B)` | A |
| `truthtable A and B` | the full table |
| `union {1,2}, {2,3}` | {1, 2, 3} |
| `intersection {1,2}, {2,3}` | {2} |
| `shortest [A-B:4, A-C:1, C-B:2], A, B` | A → C → B, cost 3 |

## Units, dates, money, information

| Type this | Answer |
|---|---|
| `convert 5, km, mile` | about 3.107 |
| `convert 100, degC, degF` | 212 |
| `days 2026-01-01, 2026-12-31` | 364 |
| `simple 1000, 10, 2` | 200 interest |
| `compound 1000, 10, 2` | 1210 total |
| `emi 100000, 12, 12` | about 8884.88 per month |
| `entropy 0.5, 0.5` | 1 bit |
| `plot x^2, x, -5, 5` | saves a graph picture under `runs\plots\` |

`simple`/`compound` = money, yearly %, years. `emi` = loan, yearly %, months. `entropy` takes probabilities.

## System

| Type this | Answer |
|---|---|
| `help` | list of commands |
| `ask` | asks for the missing information |
| `unsupported` | says it cannot do this |

---

## Plain math (no command word)

Just type the math; the reader decides calculate / simplify / solve / true-false / inequality:

| Type this | Answer |
|---|---|
| `12432*45/35345(9)` | 1006992/7069, about 142.45 |
| `{[(8+4)÷3]×5}-6` | 14 |
| `18 ÷ 3 of 2 + 4` | 7 |
| `2 1/2 + 1 1/3` | 23/6 |
| `12/18` | 2/3 |
| `√50` | 5√2 |
| `2x+3x-x` | 4x |
| `(x^2-1)/(x-1)` | x + 1, where x ≠ 1 |
| `(a+b)^2-(a-b)^2` | 4ab |
| `1/(x+1)+1/(x-1)` | 2x/(x^2-1), where x ≠ 1 and x ≠ -1 |
| `sin²x+cos²x` | 1 |
| `sin 2x` | sin(2x) |
| `2x+5=15` | x = 5 |
| `x^2<4` | -2 < x < 2 |
| `2=2` | true |
| `45+90` | 135 |

Reading rules: `× * ·` multiply, `÷ /` divide, `3 x 4` between numbers is multiply,
`( ) [ ] { }` are all brackets, stuck-together multiplies (`2x`, `3(4+1)`),
order is brackets → powers → `of` → ×÷ left-to-right → +−,
`² ³` are powers, `√` square root, `π` pi, `!` factorial, `|x|` absolute value,
`2 1/2` (with space) is a mixed number, `%` is ÷100, `sin 2x` means sin(2x),
`sin²x` means (sin x)², commas inside numbers are ignored.

Two readings are shown when ambiguous: `8/2(2+2)` gives both 16 and 1.
`840 + 10%` asks whether you mean 840.1 or 924. Plain answers always start with `I read: ...`.

## Worded requests (trained model, `demo.py`)

Type sentences; the stage model converts them to a command, then the calculator answers.
Stage1 model knows core commands only — later stages add the rest.

```
>>> what is 25% of 840
  hidden    : what is N1% of N2
  model     : percent N1, N2
  I read: percent 25, 840. Answer: 210
```

```
>>> calculate 25+20
  model     : calc N1+N2
  I read: calc 25+20. Answer: 45
```
