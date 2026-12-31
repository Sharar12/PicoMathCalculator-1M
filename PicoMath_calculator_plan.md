# PicoMath Calculator: Build Plan

A model under 1,000,000 parameters that understands a math request. Math tools then solve it. No program code in this file.

---

## 1. How it works

1. You type: `what is 25% of 840`
2. A small program hides the numbers: `what is N1% of N2`
3. The model writes a fixed command: `percent N1 N2`
4. The program puts the numbers back: `percent 25 840`
5. The math tool solves it: `210`
6. You see: `I read: percent 25 840. Answer: 210`

If you type a fixed command yourself, skip the model and go straight to the math tool.

Hiding numbers matters: a tiny model never has to copy long numbers, so it cannot mistype them. Each hidden number is one symbol. Allow up to 20. Number words like "twelve thousand" are turned into digits first by a fixed rule.

### 1.1 Normal math typing (no command word, no model)

| What you type | Path |
|---|---|
| A fixed command | straight to the math tool |
| Plain math | rule-based reader, then math tool |
| Words | model, then math tool |

**Plain math** means every word in it is a known function (`sin`, `log`, `sqrt` ...), a known name (`pi`, `e`, `of`, `deg`) or a single letter.

**What the reader does**

| Input has | Action |
|---|---|
| only numbers | calculate |
| letters, no `=` | simplify |
| `=` and letters | solve for `x`; if unclear, ask which letter |
| `=` and only numbers | say true or false |
| `<` `>` `≤` `≥` and letters | solve the inequality |

**Reading rules**

- `×` `*` `·` mean multiply. `÷` `/` mean divide.
- `x` between two numbers means multiply (`3 x 4`). Otherwise it is a letter.
- `( )`, `[ ]`, `{ }` all work as brackets.
- Stuck together means multiply: `2x`, `3(4+1)`, `(2)(3)`, `35345(9)`.
- Order: brackets, powers, `of`, then × ÷ left to right, then + −.
- `²` `³` are powers. `√` is square root. `π` is pi. `!` is factorial. `|x|` is absolute value.
- `2 1/2` (with a space) means two and a half.
- `%` means ÷ 100.
- `sin 2x` means sin(2x). `sin²x` means (sin x)².
- Commas inside numbers are ignored: `5,00,000`.

**When there are two possible readings**

- Divide followed by a stuck-together product, such as `8/2(2+2)` or `1/2x`: show both readings and both answers. For `8/2(2+2)` they are 16 and 1.
- `840 + 10%`: ask whether you mean 840.1 or 924.

**Answers**

- Always show `I read: ...` first.
- Give the exact answer and a decimal.
- If simplifying removes a bottom part, say which values are not allowed.

**Examples**

| You type | Answer |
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
| `2x+5=15` | x = 5 |

---

## 2. What it covers

### 2.1 Command rules

- Shape: `command input, input, input`
- Commas separate inputs. Commas inside `( ) [ ] { }` belong to that part.
- Write numbers without commas: `1000000`.
- `^` is power. `2x` means 2 × x.
- `pi`, `e`, `i`, `inf` are known names.
- Angles are in radians unless you write `deg`.
- If no variable is named, use `x` (or the only letter present).

### 2.2 Arithmetic

| Command | Answer |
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
| `digits pi, 20` | 3.1415926535897932385 |

### 2.3 Number theory

| Command | Answer |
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

### 2.4 Algebra

| Command | Answer |
|---|---|
| `simplify (x^2-1)/(x-1)` | x + 1 |
| `expand (x+2)^3` | x^3 + 6x^2 + 12x + 8 |
| `factor x^2-9` | (x-3)(x+3) |
| `partfrac 1/(x^2-1)` | 1/(2(x-1)) - 1/(2(x+1)) |
| `sub x^2+1, x=3` | 10 |
| `polydiv x^3-1, x-1` | x^2 + x + 1, remainder 0 |

### 2.5 Equations and inequalities

| Command | Answer |
|---|---|
| `solve 2x+3=11` | x = 4 |
| `solve x^2-5x+6=0` | 2, 3 |
| `solve x^2+1=0` | -i, i |
| `system x+y=5, x-y=1` | x = 3, y = 2 |
| `ineq x^2<4` | -2 < x < 2 |
| `nsolve cos(x)=x, x, 1` | about 0.739085 |

### 2.6 Trigonometry

| Command | Answer |
|---|---|
| `calc sin(30 deg)` | 1/2 |
| `calc cos(pi/3)` | 1/2 |
| `calc atan(1)` | pi/4 |
| `calc sinh(0)` | 0 |
| `todeg pi/6` | 30° |
| `torad 180` | pi |
| `simplify sin(x)^2+cos(x)^2` | 1 |
| `trigexpand sin(2x)` | 2 sin(x) cos(x) |
| `solve sin(x)=1/2, x, 0, 2pi` | pi/6, 5pi/6 |
| `same sin(2x), 2sin(x)cos(x)` | yes |
| `triangle a=3, b=4, c=5` | angles 36.87°, 53.13°, 90° |
| `triangle a=5, b=7, C=60 deg` | c = sqrt(39), about 6.245 |

### 2.7 Logarithms and exponents

| Command | Answer |
|---|---|
| `calc log(1000, 10)` | 3 |
| `calc ln(e^5)` | 5 |
| `solve 2^x=32` | 5 |

### 2.8 Complex numbers

| Command | Answer |
|---|---|
| `calc (3+4i)*(1-2i)` | 11 - 2i |
| `calc abs(3+4i)` | 5 |
| `polar 1+i` | length sqrt(2), angle 45° |
| `solve z^3=1` | 1, -1/2 ± (sqrt(3)/2)i |

### 2.9 Calculus

| Command | Answer |
|---|---|
| `diff x^3` | 3x^2 |
| `diff x^2*y^3, y` | 3x^2 y^2 |
| `diff sin(x), x, 2` | -sin(x) |
| `integrate 2x` | x^2 + C |
| `integrate x^2, x, 0, 3` | 9 |
| `limit sin(x)/x, x, 0` | 1 |
| `series exp(x), x, 0, 4` | 1 + x + x^2/2 + x^3/6 + ... |
| `tangent x^2, 3` | y = 6x - 9 |
| `extrema x^3-3x` | max at (-1, 2), min at (1, -2) |

### 2.10 Many variables and vector calculus

| Command | Answer |
|---|---|
| `grad x^2*y+z` | [2xy, x^2, 1] |
| `divergence [x*y, y*z, z*x]` | x + y + z |
| `curl [-y, x, 0]` | [0, 0, 2] |
| `dblintegrate x*y, x, 0, 1, y, 0, 2` | 1 |

### 2.11 Differential equations

| Command | Answer |
|---|---|
| `ode y'=y` | y = C e^x |
| `ode y'=2x, y(0)=1` | y = x^2 + 1 |
| `ode y''+y=0` | y = C1 sin(x) + C2 cos(x) |

### 2.12 Sums and sequences

| Command | Answer |
|---|---|
| `sum k, k, 1, 100` | 5050 |
| `sum 1/k^2, k, 1, inf` | pi^2/6 |
| `product k, k, 1, 5` | 120 |
| `aterm 3, 4, 10` | 39 (first, step, position) |
| `gterm 2, 3, 5` | 162 (first, ratio, position) |

### 2.13 Transforms

| Command | Answer |
|---|---|
| `laplace t` | 1/s^2 |
| `invlaplace 1/(s-2)` | e^(2t) |
| `fourier exp(-x^2)` | sqrt(pi) e^(-pi^2 k^2) |

### 2.14 Matrices

| Command | Answer |
|---|---|
| `madd [[1,2],[3,4]], [[5,6],[7,8]]` | [[6,8],[10,12]] |
| `mmul [[1,2],[3,4]], [[5,6],[7,8]]` | [[19,22],[43,50]] |
| `transpose [[1,2],[3,4]]` | [[1,3],[2,4]] |
| `det [[1,2],[3,4]]` | -2 |
| `inv [[1,2],[3,4]]` | [[-2,1],[3/2,-1/2]] |
| `rank [[1,2],[2,4]]` | 1 |
| `rref [[1,2],[3,4]]` | [[1,0],[0,1]] |
| `eigen [[2,0],[0,3]]` | 2, 3 |

### 2.15 Vectors

| Command | Answer |
|---|---|
| `dot [1,2,3], [4,5,6]` | 32 |
| `cross [1,0,0], [0,1,0]` | [0,0,1] |
| `norm [3,4]` | 5 |
| `angle [1,0], [0,1]` | 90° |

### 2.16 Shapes

| Command | Answer |
|---|---|
| `area circle, 7` | 49pi, about 153.94 |
| `area triangle, 3, 4, 5` | 6 |
| `area rectangle, 4, 6` | 24 |
| `volume sphere, 3` | 36pi, about 113.10 |
| `volume cylinder, 2, 5` | 20pi, about 62.83 (radius, height) |

### 2.17 Coordinate geometry

| Command | Answer |
|---|---|
| `distance (0,0), (3,4)` | 5 |
| `midpoint (0,0), (4,6)` | (2, 3) |
| `line (1,2), (3,6)` | y = 2x |
| `crosspoint y=x, y=2-x` | (1, 1) |

### 2.18 Statistics

| Command | Answer |
|---|---|
| `mean 4, 8, 9` | 7 |
| `median 3, 1, 4, 1, 5` | 3 |
| `mode 2, 3, 3, 5` | 3 |
| `pstdev 2,4,4,4,5,5,7,9` | 2 (whole group) |
| `stdev 2,4,4,4,5,5,7,9` | about 2.138 (sample) |
| `regress (1,2), (2,4), (3,6)` | y = 2x |

### 2.19 Probability and counting

| Command | Answer |
|---|---|
| `ncr 5, 2` | 10 |
| `npr 5, 2` | 20 |
| `binom 10, 3, 0.5` | 0.1171875 (tries, wins, chance) |
| `poisson 2, 3` | about 0.224 (count, average) |
| `normalcdf 1.96, 0, 1` | about 0.975 (value, mean, spread) |

### 2.20 Optimization and numerical

| Command | Answer |
|---|---|
| `minimize x^2-4x+1` | -3 at x = 2 |
| `maximize 3x+2y, x+y<=4, x<=2, x>=0, y>=0` | 10 at x = 2, y = 2 |
| `nintegrate exp(-x^2), x, 0, 1` | about 0.746824 |

### 2.21 Logic, sets and graphs

| Command | Answer |
|---|---|
| `logic (A and B) or (A and not B)` | A |
| `truthtable A and B` | the full table |
| `union {1,2}, {2,3}` | {1, 2, 3} |
| `intersection {1,2}, {2,3}` | {2} |
| `shortest [A-B:4, A-C:1, C-B:2], A, B` | A → C → B, cost 3 |

### 2.22 Units, dates and money

| Command | Answer |
|---|---|
| `convert 5, km, mile` | about 3.107 |
| `convert 100, degC, degF` | 212 |
| `days 2026-01-01, 2026-12-31` | 364 |
| `simple 1000, 10, 2` | 200 interest (money, yearly %, years) |
| `compound 1000, 10, 2` | 1210 total (money, yearly %, years) |
| `emi 100000, 12, 12` | about 8884.88 per month (loan, yearly %, months) |

### 2.23 Information and graphs

| Command | Answer |
|---|---|
| `entropy 0.5, 0.5` | 1 bit |
| `plot x^2, x, -5, 5` | a graph picture |

### 2.24 System

| Command | Answer |
|---|---|
| `help` | list of commands |
| `ask` | asks for the missing information |
| `unsupported` | says it cannot do this |

### Not covered

Proofs, unsolved problems, long story problems, and advanced theory such as topology. Some hard integrals and equations give only an approximate answer, or none.

**Math tools:** SymPy, mpmath, SciPy, NetworkX, Pint, Matplotlib. Items like `triangle`, `area` and `emi` are small fixed formulas in your program.

---

## 3. Safety rules

- Never run the model's text as program code.
- Accept only the listed commands, function names, letters, digits and signs.
- SymPy's text reader can run code, so check the text **before** giving it to SymPy.
- Solve in a separate process with a 10 second time limit and a memory limit.
- Block huge jobs, such as the factorial of a billion.

---

## 4. Steps

### Step 0. Environment (fixed, do not change)

- GPU: NVIDIA GeForce RTX 5070 Ti Laptop, 12.2 GB, compute 12.0. Use the cu128 PyTorch build (verified: torch 2.11.0+cu128, bf16).
- Everything writable stays in this project folder on D: — venv (`.venv/`), pip/uv/torch/HuggingFace/CUDA caches and `TEMP` (`.cache/…`), data, runs, checkpoints. Nothing new is written to C:.
- Before any python/pip/training command: `. .\env.ps1` (pins all cache env vars + 14 CPU threads + ~10 GB GPU fraction). One-time install: `.\setup.ps1`. Check: `.\.venv\Scripts\python.exe scripts\verify_gpu.py`.

### Step 0. Save
Keep the current PicoMath checkpoint and files. This is a **new model** with letters, so the digit model's weights are not reused.

### Step 1. Math tool and commands (no model)
Write the exact rule for every command. Connect each to a math tool. Where possible, check answers: put roots back into the equation, differentiate an integral, multiply a matrix by its inverse.

*Done when:* every command passes at least 20 tests, including wrong input. You now have a working calculator.

Also build the plain math reader (part 1.1). Test it on at least 200 typed expressions, including school simplification questions.
*Done when:* every one of them passes.

### Step 2. Number hiding
Build the hide and restore program.

*Done when:* 100,000 random requests restore exactly.

### Step 3. Human test set (before training)
People write at least 3 requests per command in their own words, with the correct command for each. Lock this set. The data maker and training never see it.

### Step 4. Data maker
- Write at least 50 sentence patterns per command.
- Use the local 9B agent model to reword them in many ways.
- Check by rule: every hidden number is kept, and the command is valid. Throw bad ones away.
- Include words mixed with math, such as `can you simplify (x^2-1)/(x-1)`.
- Check 500 samples by hand.
- Add typos, capital letters, missing spaces, and different signs (`*`, `×`, `x`).
- About 10% of data: chat, proofs or story problems → `unsupported`. Missing information → `ask`.
- For validation, hold out **whole sentence patterns**, not only numbers.
- Make all areas about equal.

*Done when:* 100,000 samples pass the checks.

### Step 5. Model

| Setting | Plain (build first) | Looped (try second) |
|---|---|---|
| Width | 128 | 160 |
| Layers | 5 | 3, used 3 times |
| Heads | 4 | 5 |
| Feed-forward inner size | 336 | 432 |
| Symbol slots | 128 | 128 |
| Parameters | 990,592 | 951,360 |

Symbols are single characters, plus hidden-number symbols and control symbols. Length limit: 512. The program must stop if parameters are over 1,000,000.

### Step 6. Training
- GPU only, 10 GB memory cap, at most 14 CPU threads, all files inside the project folder.
- AdamW, learning rate 0.001, warm-up 500 steps, weight decay 0.1, clip 1.0, bfloat16.
- Score only the command, not the request.
- Start with arithmetic, percent and root. When they pass, add the other areas one group at a time, always mixed with the old ones.
- Give failing areas more samples.
- Lower the learning rate smoothly at the end.

---

## 5. Pass marks (command exactly right)

| Test | Target |
|---|---|
| Known wording, new numbers | 99% |
| New wording | 95% |
| Human test set | 90% |
| Correctly says `unsupported` | 95% |

Also report how often the **final answer** is right. These are targets, not promises.

Use the human test set once, at the end.

---

## 6. Compare

- **Rules only, no model.** The model must beat this, or it is not needed.
- **2 or 3 general models of 0.6B to 1.7B**, asked to write the same commands. This shows whether the tiny model can match them.

Report speed, memory and file size too.

---

## 7. If it fails

1. Look at wrong commands and group them by type.
2. Check the data for that type.
3. Add more sentence patterns.
4. Try the looped model.
5. Shrink the command list and say so in the report.
