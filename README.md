---
license: mit
library_name: pytorch
language:
  - en
tags:
  - math
  - transformer
  - text-to-command
  - sympy
  - sub-1m-parameters
pipeline_tag: text-generation
---

# PicoMath Calculator (under 1M parameters)

**Code:** https://github.com/Sharar12/PicoMathCalculator-1M · **Model checkpoints:** this Hugging Face repo (`checkpoint_stage1.pt` … `checkpoint_stage6.pt`) · **License:** MIT

A transformer with **844,048 parameters** that understands a worded math request and writes a
fixed calculator command. Deterministic math tools (SymPy, mpmath, SciPy, NetworkX, Matplotlib)
then solve it exactly. The model never does arithmetic itself — it only translates language
into a command, so numbers are hidden (`N1`, `N2`, …) before translation and restored after,
meaning a tiny model can never mistype a long number.

```
You type:      what is 25% of 840
Hidden:        what is N1% of N2
Model writes:  percent N1, N2
Restored:      percent 25, 840
Math tool:     210
You see:       I read: percent 25, 840. Answer: 210
```

Three input routes (plan §1.1):

| You type | Path |
|---|---|
| A fixed command (`percent 25, 840`) | straight to the math tool |
| Plain math (`2x+5=15`, `√50`) | rule-based reader → math tool |
| Words (`what is 25% of 840`) | model → command → math tool |

## Quick start

Requires Python 3.11, an NVIDIA GPU (developed on an RTX 5070 Ti Laptop, 12 GB), and PowerShell.
All caches, the virtualenv, data, runs and checkpoints stay inside the project folder:

```powershell
.\setup.ps1   # one-time: creates .venv on this drive, installs torch cu128 + deps, verifies GPU
```

Calculator only (no model needed):

```powershell
.\env.ps1
.\.venv\Scripts\python.exe -m picomath "percent 25, 840"
.\.venv\Scripts\python.exe -m picomath "8/2(2+2)"        # shows both readings: 16 and 1
.\.venv\Scripts\python.exe -m picomath "solve x^2-5x+6=0"
```

See [COMMANDS.md](COMMANDS.md) for all 99 commands with examples.

Demo the trained model on worded requests:

```powershell
.\.venv\Scripts\python.exe demo.py                  # loads checkpoint_stage1.pt, interactive
.\.venv\Scripts\python.exe demo.py "what is 25% of 840"
.\.venv\Scripts\python.exe demo.py --force-model "calc 25+20"   # force every input through the model
```

## Training

Staged curriculum — each stage adds a command group and continues from the previous
stage's **best** checkpoint (best = highest validation exact-match, checked during training):

```powershell
.\.venv\Scripts\python.exe train.py --stage stage1     # core: calc/percent/root/change/divmod/round/digits
.\.venv\Scripts\python.exe train.py --stage stageall   # stage1..stage6 in order, skips finished stages
```

| Stage | Adds |
|---|---|
| stage1 | calc, percent, root, change, divmod, round, digits |
| stage2 | number theory (isprime, factorint, gcd, factorial, fib, …) |
| stage3 | algebra & equations (simplify, expand, factor, solve, system, ineq, nsolve) |
| stage4 | trig & calculus (diff, integrate, limit, ode, grad, curl, …) |
| stage5 | sums, transforms, matrices, vectors |
| stage6 | shapes, geometry, statistics, probability, optimization, logic, units, money, plot |

Training: GPU only, bf16 autocast, AdamW lr 1e-3 with 500-step warmup → cosine decay,
weight decay 0.1, grad-clip 1.0, loss on command tokens only, stops early when
`val_acc` reaches 1.0000 (or at the `--steps` cap). Checkpoints land in `runs/train/`
as `checkpoint_stage<N>.pt` (best model per stage); the stage6 checkpoint is the full model.

PyCharm: interpreter `.venv\Scripts\python.exe`, working directory = project root,
Parameters e.g. `stage1` or `stageall`.

## Architecture

Decoder-only transformer (request + `<sep>` + command in one sequence, loss on the command):

| Setting | Plain model | Looped variant (`--looped`) |
|---|---|---|
| Width | 128 | 160 |
| Layers | 5 | 3 blocks reused 3× |
| Heads | 4 | 5 |
| Feed-forward | 336 | 432 |
| Parameters | **844,048** | 817,616 (vocab-dependent, hard cap 1,000,000 enforced in code) |

Tokens are characters plus 20 number tokens (`N1`…`N20`) and control symbols; max length 512.
Number words are converted to digits by rule before hiding ("twelve thousand" → `12050`).

## Data

`src/picamath/datamaker.py` generates 100k synthetic samples from 104 templates covering all
commands (≈10% `unsupported`/`ask`), with typos/case/operator noise. Validation holds out whole
templates (plus new-number samples), and the first template of every command always trains.
Output: `data/train.jsonl` (88,799), `data/val.jsonl` (11,183), `data/human_test.jsonl` (288, locked —
never trained on). Every generated command is verified by running it through the calculator.

## Project layout

```
src/picamath/
  expr.py        safe recursive-descent math parser + formatter (no eval)
  calculator.py  all 99 commands + plain-math reader (plan §1.1)
  hiding.py      number hiding/restore + number-word conversion (100k round-trip tested)
  datamaker.py   template-based data generation (Step 4)
  model.py       <1M transformer, vocab/tokenizer, greedy generation
  service.py     worker subprocess: 10 s timeout; worker caps its own memory (JobObject)
  worker.py / __main__.py   solver subprocess + CLI
train.py         staged GPU training (Step 6)
demo.py          interactive model demo
scripts/verify_gpu.py     CUDA/bf16 smoke test
tests/           calculator, plain-reader and pipeline (hiding/data/model) tests
COMMANDS.md      every command with examples
PicoMath_calculator_plan.md   the full build plan
env.ps1 / setup.ps1         D:-only caches + one-time environment setup
```

## Safety

User text is never executed: a custom tokenizer/parser builds SymPy expressions from an
allow-list only. Solving runs in a separate process with a 10-second timeout and a
~1 GB memory cap; huge jobs (factorial of a billion, giant powers) are blocked.

## Status & limitations

Stage1–6 checkpoints are included in this Hugging Face repo (`checkpoint_stage6.pt` = full model).
Known limits, honestly: the model only translates patterns resembling its training templates
(calc shapes up to 5 numbers, ≤20 hidden numbers, 512-token context) — long or novel expressions
are handled by the rule-based calculator path instead, which is exact. `val_acc=1.0000` refers to
the internal validation check subset; the full-val exact-match is printed at the end of each run.

## License

MIT
