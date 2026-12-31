"""Train PicoMath on the NVIDIA GPU (plan Step 6).

PyCharm: interpreter = .venv\\Scripts\\python.exe, working directory = project root, Run.
Terminal equivalent:  .\\env.ps1; .\\.venv\\Scripts\\python.exe train.py --steps 3000

Stage training: type stage1..stage6 (PyCharm parameter, or at the prompt if you
run with no parameters). stage1 = core only (calc/percent/root/...), stage2 adds
the next group, ... stage6 = everything. Continue from the previous stage with
--init runs\\train\\checkpoint.pt. No stage = automatic curriculum (default).

GPU only, <=10 GB, <=14 CPU threads (src/picamath/config.py), bf16 autocast,
AdamW lr 1e-3 -> cosine, warm-up 500 steps, wd 0.1, clip 1.0, loss on command only.
Curriculum: arithmetic/percent/root first, then areas added one group at a time (always mixed).
If data/*.jsonl is missing it is generated first (100k, seed 42)."""
import argparse
import json
import math
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import torch  # noqa: E402
import torch.nn.functional as F  # noqa: E402

from picomath.config import get_device  # noqa: E402
from picomath.hiding import restore  # noqa: E402
from picomath.model import Vocab, build_batch, generate, make_model  # noqa: E402

# ===================== STAGES (type these words to run a stage) =====================
# Type in PyCharm Parameters (or at the prompt):  stage1 / stage2 / stage3 / stage4 / stage5 / stage6 / stageall / all
#   stageall     : train stage1..stage6 in order in ONE run; stages whose checkpoint_stage<N>.pt already
#                  exists are skipped (continue), missing ones are trained (start). Add --restart to redo all.
# Stages are CUMULATIVE: each stage trains on its own words PLUS all stages before it.
#   stage1 : arithmetic words         -> calc percent root change divmod round digits        (CORE below)
#   stage2 : number-theory words      -> isprime factorint divisors gcd lcm nextprime powmod modinv base factorial fib
#   stage3 : algebra/equation words   -> simplify expand factor partfrac sub polydiv solve system ineq nsolve
#   stage4 : trig/calculus words      -> todeg torad trigexpand same triangle polar diff integrate limit series tangent extrema grad divergence curl dblintegrate ode
#   stage5 : sums/transform/matrix    -> sum product aterm gterm laplace invlaplace fourier madd mmul transpose det inv rank rref eigen dot cross norm angle
#   stage6 : shapes/stats/logic/units -> area volume distance midpoint line crosspoint mean median mode pstdev stdev regress
#                                        ncr npr binom poisson normalcdf minimize maximize nintegrate logic truthtable union intersection shortest
#                                        convert days simple compound emi entropy plot ask unsupported
# Order matters: stage2 needs the stage1 model file (checkpoint_stage1.pt), stage3 needs checkpoint_stage2.pt, etc.
# Each finished stage saves its own checkpoint_stage<N>.pt, and the next stage continues training from it.
# To change WHICH words are in a stage, edit the CORE / GROUPS sets below (add/remove words in the { }).
# To change WHICH stage runs by default, edit the --stage argument default in main() (search for "--stage").
CORE = {"calc", "percent", "root", "change", "divmod", "round", "digits"}  # <- stage1 words
GROUPS = [
    # stage2 adds these words:
    {"isprime", "factorint", "divisors", "gcd", "lcm", "nextprime", "powmod", "modinv", "base", "factorial", "fib"},
    # stage3 adds these words:
    {"simplify", "expand", "factor", "partfrac", "sub", "polydiv", "solve", "system", "ineq", "nsolve"},
    # stage4 adds these words:
    {"todeg", "torad", "trigexpand", "same", "triangle", "polar", "diff", "integrate", "limit",
     "series", "tangent", "extrema", "grad", "divergence", "curl", "dblintegrate", "ode"},
    # stage5 adds these words:
    {"sum", "product", "aterm", "gterm", "laplace", "invlaplace", "fourier",
     "madd", "mmul", "transpose", "det", "inv", "rank", "rref", "eigen", "dot", "cross", "norm", "angle"},
    # stage6 adds these words:
    {"area", "volume", "distance", "midpoint", "line", "crosspoint", "mean", "median", "mode",
     "pstdev", "stdev", "regress", "ncr", "npr", "binom", "poisson", "normalcdf", "minimize",
     "maximize", "nintegrate", "logic", "truthtable", "union", "intersection", "shortest",
     "convert", "days", "simple", "compound", "emi", "entropy", "plot", "ask", "unsupported"},
]


def load_jsonl(path):
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def ensure_data(n):
    data = ROOT / "data"
    if not (data / "train.jsonl").exists():
        print("data missing -> generating...")
        from picomath.datamaker import generate as gen_data, generate_human
        train, val = gen_data(n, 42)
        human = generate_human()
        data.mkdir(parents=True, exist_ok=True)
        for name, rows in (("train", train), ("val", val), ("human_test", human)):
            with open(data / f"{name}.jsonl", "w", encoding="utf-8") as f:
                for s in rows:
                    f.write(json.dumps(s) + "\n")
        print(f"wrote train={len(train)} val={len(val)} human={len(human)}")


def allowed_cmds(stage):
    allowed = set(CORE)
    for g in GROUPS[:stage]:
        allowed |= g
    return allowed


def is_stageall(text):
    return str(text).strip().lower() in ("stageall", "stage-all", "allstages", "all-stages")


def parse_stage(text):
    """'stage1'..'stage6' / '1'..'6' -> internal stage 0..5; 'all' -> 5; '' -> None (curriculum)."""
    s = str(text).strip().lower().removeprefix("stage").strip()
    if s in ("", "all"):
        return len(GROUPS) if s == "all" else None
    if s.isdigit() and 1 <= int(s) <= len(GROUPS) + 1:
        return int(s) - 1
    raise SystemExit(f"stage must be stage1..stage{len(GROUPS) + 1} or all, got {text!r}")


def lr_at(step, total, base=1e-3, warmup=500):
    if step < warmup:
        return base * (step + 1) / warmup
    t = (step - warmup) / max(1, total - warmup)
    return base * 0.5 * (1 + math.cos(math.pi * min(1.0, t)))


@torch.no_grad()
def evaluate(model, vocab, rows, device, limit=300, looped=False):
    """Exact command match (plan §5). Returns (exact, final_answer_ok)."""
    from picomath.calculator import run_command
    model.eval()
    exact = final = tried = 0
    for s in rows[:limit]:
        pred = generate(model, vocab, s["request"], device)
        tried += 1
        if pred.strip() == s["command"].strip():
            exact += 1
            final += 1
            continue
        try:
            got = run_command(restore(pred, s["numbers"]))
            want = run_command(restore(s["command"], s["numbers"]))
            final += int(got.strip() == want.strip())
        except Exception:
            pass
    return (exact / tried if tried else 0.0, final / tried if tried else 0.0)


@torch.no_grad()
def val_loss(model, vocab, rows, device, chunk=128):
    """Mean command-token loss on validation rows (cheap proxy for exact-match; used to keep the BEST model)."""
    model.eval()
    total, n = 0.0, 0
    for i in range(0, len(rows), chunk):
        part = rows[i:i + chunk]
        x, y = build_batch([(s["request"], s["command"]) for s in part], vocab, device)
        with torch.autocast("cuda", dtype=torch.bfloat16):
            logits = model(x)
        total += F.cross_entropy(logits[:, :-1].float().reshape(-1, logits.size(-1)),
                                 y[:, 1:].reshape(-1), ignore_index=-100, reduction="sum").item()
        n += int((y[:, 1:] != -100).sum())
    model.train()
    return total / max(1, n)


def run_all_stages(args):
    """stageall: train stage1..stage6 in order. Existing checkpoint_stage<N>.pt = done (skip = continue);
    missing = train now (start). Each stage continues from the previous stage's BEST model (handled in main)."""
    out = ROOT / args.out
    for n in range(1, len(GROUPS) + 2):
        ckpt = out / f"checkpoint_stage{n}.pt"
        if ckpt.exists() and not args.restart:
            print(f"stageall: stage{n} already done ({ckpt}) - skipping, continuing from it")
            continue
        print(f"===== stageall: training stage{n}/{len(GROUPS) + 1} =====", flush=True)
        child = ["--stage", f"stage{n}", "--steps", str(args.steps), "--batch", str(args.batch),
                 "--lr", str(args.lr), "--data-n", str(args.data_n), "--eval-limit", str(args.eval_limit),
                 "--eval-every", str(args.eval_every), "--target-acc", str(args.target_acc),
                 "--val-acc-n", str(args.val_acc_n), "--out", args.out, "--seed", str(args.seed)]
        if args.looped:
            child.append("--looped")
        if n == 1 and args.init:
            child += ["--init", args.init]
        if n == len(GROUPS) + 1 and args.eval_human:
            child.append("--eval-human")
        rc = main(child)
        if rc != 0:
            return rc
    print("stageall: all stages complete.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="PicoMath GPU training (plan Step 6)")
    ap.add_argument("--steps", type=int, default=3000)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--data-n", type=int, default=100_000)
    ap.add_argument("--looped", action="store_true", help="looped model (Step 5 second variant)")
    ap.add_argument("--stage", default="stageall", help="stage1..stage6, stageall (all stages in order, skip done), or all")
    ap.add_argument("--restart", action="store_true", help="with stageall: retrain every stage even if its checkpoint exists")
    ap.add_argument("--init", default=None, help="checkpoint to continue from, e.g. runs/train/checkpoint.pt")
    ap.add_argument("--eval-limit", type=int, default=300)
    ap.add_argument("--eval-every", type=int, default=250, help="steps between best-model checks (by validation loss)")
    ap.add_argument("--target-acc", type=float, default=1.0, help="stop training early when val exact-match accuracy reaches this (val_acc)")
    ap.add_argument("--val-acc-n", type=int, default=48, help="val samples used for each val_acc check")
    ap.add_argument("--no-curriculum", action="store_true")
    ap.add_argument("--eval-human", action="store_true", help="also score the locked human set (use once at the end)")
    ap.add_argument("--out", default="runs/train")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args(argv)
    if args.stage is None and not args.no_curriculum and sys.stdin.isatty():
        args.stage = input("Type stage1..stage6 (Enter = automatic curriculum): ").strip() or None
    if args.stage and is_stageall(args.stage):
        return run_all_stages(args)
    fixed_stage = parse_stage(args.stage) if args.stage else None

    torch.manual_seed(args.seed)
    rng = random.Random(args.seed)
    ensure_data(args.data_n)
    train = load_jsonl(ROOT / "data/train.jsonl")
    val = load_jsonl(ROOT / "data/val.jsonl")
    reqs = [s["request"] for s in train] + [s["command"] for s in train]
    vocab = Vocab(reqs)
    device = get_device()
    print(f"device={device} {torch.cuda.get_device_name(0)} vocab={len(vocab)} train={len(train)} val={len(val)}")

    model = make_model(len(vocab), looped=args.looped).to(device)
    print(f"params={model.count_params()} (cap 1,000,000) looped={args.looped}")
    if args.init:
        ckpt0 = torch.load(ROOT / args.init, map_location=device)
        model.load_state_dict(ckpt0["state"])
        print(f"init from {args.init}")
    elif fixed_stage:  # stage2+ only starts once the previous stage's model exists, and continues from it
        prev = ROOT / args.out / f"checkpoint_stage{fixed_stage}.pt"
        if not prev.exists():
            raise SystemExit(f"stage{fixed_stage + 1} needs the stage{fixed_stage} model first: {prev} not found. "
                             f"Run stage{fixed_stage} first.")
        model.load_state_dict(torch.load(prev, map_location=device)["state"])
        print(f"init from previous stage BEST model {prev}")
    if fixed_stage is not None:
        print(f"stage={fixed_stage + 1}: training on {len(allowed_cmds(fixed_stage))} commands only")
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.1)

    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    pools = {}
    for stage in range(len(GROUPS) + 1):
        allowed = allowed_cmds(stage)
        pools[stage] = [s for s in train if s["cmd"] in allowed] or train

    model.train()
    best_loss, best_acc, best_state = float("inf"), -1.0, None  # BEST = highest val_acc (loss tiebreak), not last step
    reached_target = False
    for step in range(args.steps):
        for g in opt.param_groups:
            g["lr"] = lr_at(step, args.steps, args.lr)
        stage = fixed_stage if fixed_stage is not None else (
            len(GROUPS) if args.no_curriculum else min(len(GROUPS), int(step / max(1, args.steps) * (len(GROUPS) + 1))))
        pool = pools[stage]
        batch = [pool[rng.randrange(len(pool))] for _ in range(args.batch)]
        x, y = build_batch([(s["request"], s["command"]) for s in batch], vocab, device)
        with torch.autocast("cuda", dtype=torch.bfloat16):
            logits = model(x)
            loss = F.cross_entropy(logits[:, :-1].reshape(-1, logits.size(-1)), y[:, 1:].reshape(-1), ignore_index=-100)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        if (step + 1) % max(1, args.eval_every) == 0 or step == args.steps - 1:
            rows = [s for s in val if s["cmd"] in allowed_cmds(stage)][:1024]
            vl = val_loss(model, vocab, rows, device)
            acc, _ = evaluate(model, vocab, rows, device, limit=args.val_acc_n)
            is_best = acc > best_acc or (acc == best_acc and vl < best_loss)
            if is_best:
                best_acc, best_loss = acc, vl
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            print(f"  step {step}: val_loss={vl:.4f} val_acc={acc:.4f} best_acc={best_acc:.4f}"
                  f"{' BEST (saved)' if is_best else ''}", flush=True)
            model.train()
            if acc >= args.target_acc:
                print(f"TARGET REACHED: val_acc={acc:.4f} >= {args.target_acc} at step {step} - stopping.", flush=True)
                reached_target = True
                break
        if step % 100 == 0 or step == args.steps - 1:
            samples = [s for s in val if s["cmd"] in allowed_cmds(stage)][:3]
            demos = " | ".join(generate(model, vocab, s["request"], device) for s in samples)
            print(f"step {step}/{args.steps} stage={stage} loss={loss.item():.4f} "
                  f"lr={opt.param_groups[0]['lr']:.2e} ({time.time()-t0:.0f}s) demo: {demos[:160]}", flush=True)

    if not reached_target:
        print(f"stopped at step cap {args.steps} without reaching target val_acc={args.target_acc} (best_acc={best_acc:.4f})")
    if best_state is not None:  # restore the BEST snapshot before scoring/saving (next stage uses this too)
        model.load_state_dict({k: v.to(device) for k, v in best_state.items()})
        print(f"using BEST model (val_acc={best_acc:.4f}, val_loss={best_loss:.4f})")
    val_rows = [s for s in val if fixed_stage is None or s["cmd"] in allowed_cmds(fixed_stage)]
    exact, final = evaluate(model, vocab, val_rows, device, limit=args.eval_limit)
    print(f"VAL exact-command={exact:.1%} final-answer={final:.1%} (targets: new wording 95%, human 90%)")
    if args.eval_human:
        human = load_jsonl(ROOT / "data/human_test.jsonl")
        hx, hf = evaluate(model, vocab, human, device, limit=len(human))
        print(f"HUMAN exact-command={hx:.1%} final-answer={hf:.1%}")

    ckpt = out / "checkpoint.pt"
    payload = {"state": model.state_dict(), "vocab": vocab.tokens, "looped": args.looped,
               "val_exact": exact, "val_final": final, "best_val_loss": best_loss, "best_val_acc": best_acc}
    torch.save(payload, ckpt)
    print(f"saved {ckpt}  ({time.time()-t0:.0f}s total)")
    if fixed_stage is not None:  # per-stage model: required before the next stage can start
        stage_ckpt = out / f"checkpoint_stage{fixed_stage + 1}.pt"
        torch.save(payload, stage_ckpt)
        print(f"saved {stage_ckpt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
