"""Run solving in a separate process with a 10 s timeout (plan §3).
The worker additionally caps its own memory via a Windows JobObject."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TIMEOUT = 10


def run(text):
    """Returns the answer string; raises RuntimeError with a plain message on failure."""
    env = dict(os.environ)
    cache = ROOT / ".cache"
    for k, v in {"PIP_CACHE_DIR": "pip", "HF_HOME": "huggingface", "TORCH_HOME": "torch",
                 "CUDA_CACHE_PATH": "cuda", "TEMP": "temp", "TMP": "temp",
                 "PYTHONPYCACHEPREFIX": "pycache", "MPLCONFIGDIR": "matplotlib"}.items():
        env[k] = str(cache / v)
    src = str(ROOT / "src")
    env["PYTHONPATH"] = src + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "picomath.worker"],
            input=json.dumps({"text": text}), capture_output=True, text=True,
            timeout=TIMEOUT, cwd=str(ROOT), env=env,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"took longer than {TIMEOUT} seconds (blocked)")
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "worker failed").strip()[-500:])
    out = json.loads(proc.stdout.strip().splitlines()[-1])
    if not out.get("ok"):
        raise RuntimeError(out.get("error", "error"))
    return out["answer"]
