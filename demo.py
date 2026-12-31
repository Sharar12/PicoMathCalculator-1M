"""Demo/test a trained stage model (PyCharm: select this file, Run).

Examples (stage1 model understands core commands):
    what is 25% of 840
    what is the square root of 1764
    percentage change from 80 to 100

One-shot from a terminal/PyCharm Parameters:
    demo.py "what is 25% of 840"
Continuing a later stage:  demo.py --ckpt runs/train/checkpoint_stage2.pt
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import torch  # noqa: E402

from picomath.calculator import answer_plain, run_command  # noqa: E402
from picomath.expr import CalcError  # noqa: E402
from picomath.config import get_device  # noqa: E402
from picomath.hiding import hide, restore  # noqa: E402
from picomath.model import Vocab, generate, make_model  # noqa: E402


def load_model(path):
    device = get_device()
    ckpt = torch.load(ROOT / path, map_location=device)
    vocab = Vocab.__new__(Vocab)
    vocab.tokens = ckpt["vocab"]
    vocab.stoi = {t: i for i, t in enumerate(vocab.tokens)}
    vocab.itos = {i: t for t, i in vocab.stoi.items()}
    model = make_model(len(vocab), looped=ckpt.get("looped", False)).to(device)
    model.load_state_dict(ckpt["state"])
    model.eval()
    print(f"loaded {path}  (best_val_acc={ckpt.get('best_val_acc')}, best_val_loss={ckpt.get('best_val_loss')})")
    return model, vocab, device


def answer_one(model, vocab, device, text, force_model=False):
    # Plan §1.1 routing: fixed commands and plain math skip the model entirely.
    # --force-model overrides this so EVERY input goes through the model (testing only).
    try:
        kind, payload = (("model", None) if force_model else answer_plain(text))
    except CalcError as ex:
        print(f"  you typed : {text}")
        print(f"  Error: {ex}")
        return
    if kind != "model":
        print(f"  you typed : {text}")
        print(f"  route     : {'plain reader (no model)' if kind == 'answer' else kind}")
        print(f"  {payload}")
        return
    hidden, numbers = hide(text)
    pred = generate(model, vocab, hidden, device)
    try:
        restored = restore(pred, numbers)
        result = run_command(restored)
        print(f"  you typed : {text}")
        print(f"  hidden    : {hidden}")
        print(f"  model     : {pred}")
        print(f"  I read: {restored}. Answer: {result}")
    except Exception as ex:
        print(f"  you typed : {text}")
        print(f"  hidden    : {hidden}")
        print(f"  model     : {pred}   (could not run: {ex})")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Demo a trained PicoMath stage model")
    ap.add_argument("--ckpt", default="runs/train/checkpoint_stage1.pt")
    ap.add_argument("--force-model", action="store_true", help="send every input through the model (no plain-reader bypass)")
    ap.add_argument("text", nargs="*", help="one request to test (omit for interactive prompt)")
    args = ap.parse_args(argv)
    model, vocab, device = load_model(args.ckpt)
    if args.text:
        answer_one(model, vocab, device, " ".join(args.text), force_model=args.force_model)
        return 0
    print('Type a request, e.g. "what is 25% of 840". Empty line = the example. Ctrl-C to quit.')
    while True:
        try:
            line = input(">>> ").strip()
        except EOFError:
            break
        try:
            answer_one(model, vocab, device, line or "what is 25% of 840", force_model=args.force_model)
        except Exception as ex:  # keep the prompt alive on any bad input
            print(f"  Error: {ex}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
