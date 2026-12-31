"""Smoke test: CUDA + bf16 + backward on the NVIDIA GPU, caches under project root."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from picomath.config import ROOT, get_device  # noqa: E402

import torch  # noqa: E402


def main() -> int:
    for k in ("PIP_CACHE_DIR", "UV_CACHE_DIR", "HF_HOME", "TORCH_HOME", "CUDA_CACHE_PATH", "TEMP"):
        v = os.environ.get(k, "")
        assert v and Path(v).is_relative_to(ROOT), f"{k}={v!r} is not under {ROOT}"
    dev = get_device()
    p = torch.cuda.get_device_properties(0)
    print(f"torch={torch.__version__} cuda={torch.version.cuda} device={p.name} "
          f"cap={p.major}.{p.minor} total={p.total_memory / 2**30:.1f}GiB bf16={torch.cuda.is_bf16_supported()}")
    x = torch.randn(2048, 2048, device=dev, dtype=torch.bfloat16, requires_grad=True)
    loss = (x @ x).float().mean()
    loss.backward()
    torch.cuda.synchronize()
    used = torch.cuda.max_memory_allocated() / 2**30
    print(f"bf16 matmul+backward ok, loss={loss.item():.4f}, peak_gpu={used:.2f}GiB (cap 10GiB), root={ROOT}")
    assert torch.isfinite(loss)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
