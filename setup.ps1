# One-time setup. Run from the project root:  .\setup.ps1
# Venv, pip/uv/torch/HF/CUDA caches and TEMP all stay under this folder (D:).
# Only the pre-existing Python 3.11 interpreter binary (read-only) is outside.
$ErrorActionPreference = "Stop"
. .\env.ps1

$VenvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    py -3.11 -m venv (Join-Path $PSScriptRoot ".venv")
}
& $VenvPy -m pip install --upgrade pip

# Blackwell (RTX 5070 Ti, sm_120) needs the cu128+ wheel; plain PyPI torch is CPU/cuda-too-old.
& $VenvPy -m pip install torch --index-url https://download.pytorch.org/whl/cu128
& $VenvPy -m pip install -r requirements.txt
& $VenvPy -m pip install -e .

& $VenvPy scripts\verify_gpu.py
Write-Host "Done. Activate with: . .\env.ps1; .\.venv\Scripts\Activate.ps1"
