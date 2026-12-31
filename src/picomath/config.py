"""Paths/device for PicoMath. All writable paths live under the project root (D:)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache"

# Set cache env before torch/transformers are imported anywhere.
for _k, _v in {
    "PIP_CACHE_DIR": CACHE / "pip",
    "UV_CACHE_DIR": CACHE / "uv",
    "HF_HOME": CACHE / "huggingface",
    "TORCH_HOME": CACHE / "torch",
    "TORCHINDUCTOR_CACHE_DIR": CACHE / "torchinductor",
    "CUDA_CACHE_PATH": CACHE / "cuda",
    "PYTHONPYCACHEPREFIX": CACHE / "pycache",
    "TEMP": CACHE / "temp",
    "TMP": CACHE / "temp",
}.items():
    os.environ.setdefault(_k, str(_v))
    Path(str(_v)).mkdir(parents=True, exist_ok=True)

MAX_PARAMS = 1_000_000
GPU_MEM_CAP_GB = 10
MAX_CPU_THREADS = 14
MAX_LEN = 512


def get_device():
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA not available: this project trains on the NVIDIA GPU only (plan Step 6).")
    torch.set_num_threads(MAX_CPU_THREADS)
    total = torch.cuda.get_device_properties(0).total_memory / 2**30
    frac = min(1.0, GPU_MEM_CAP_GB / total)
    torch.cuda.set_per_process_memory_fraction(frac, 0)  # ~10 GB cap on this 12 GB card
    return torch.device("cuda", 0)
