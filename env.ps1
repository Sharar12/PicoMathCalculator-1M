# Dot-source this before any python/pip/uv/training command:
#   . .\env.ps1
# Pins every cache/temp location inside this project folder (D:). Nothing
# new is written to C: by pip, uv, torch, HuggingFace, CUDA or Python.
$Root = $PSScriptRoot
$Cache = Join-Path $Root ".cache"

$env:PIP_CACHE_DIR              = Join-Path $Cache "pip"
$env:UV_CACHE_DIR               = Join-Path $Cache "uv"
$env:UV_PYTHON_INSTALL_DIR      = Join-Path $Cache "uv-python"
$env:HF_HOME                    = Join-Path $Cache "huggingface"
$env:HUGGINGFACE_HUB_CACHE      = Join-Path $Cache "huggingface\hub"
$env:HF_DATASETS_CACHE          = Join-Path $Cache "huggingface\datasets"
$env:TRANSFORMERS_CACHE         = Join-Path $Cache "huggingface\transformers"
$env:TORCH_HOME                 = Join-Path $Cache "torch"
$env:TORCHINDUCTOR_CACHE_DIR    = Join-Path $Cache "torchinductor"
$env:CUDA_CACHE_PATH            = Join-Path $Cache "cuda"
$env:NUMBA_CACHE_DIR            = Join-Path $Cache "numba"
$env:MPLCONFIGDIR               = Join-Path $Cache "matplotlib"
$env:XDG_CACHE_HOME             = Join-Path $Cache "xdg"
$env:PYTHONPYCACHEPREFIX        = Join-Path $Cache "pycache"
$env:TEMP                       = Join-Path $Cache "temp"
$env:TMP                        = Join-Path $Cache "temp"
# Plan Step 6 caps: max 10 GB GPU, max 14 CPU threads.
$env:PICO_GPU_MEM_FRACTION      = "0.82"   # ~10 GB of the 12.2 GB card
$env:OMP_NUM_THREADS            = "14"
$env:MKL_NUM_THREADS            = "14"

foreach ($d in @($Cache,
    $env:PIP_CACHE_DIR, $env:UV_CACHE_DIR, $env:HF_HOME, $env:TORCH_HOME,
    $env:TORCHINDUCTOR_CACHE_DIR, $env:CUDA_CACHE_PATH, $env:NUMBA_CACHE_DIR,
    $env:MPLCONFIGDIR, $env:XDG_CACHE_HOME, $env:PYTHONPYCACHEPREFIX,
    $env:TEMP, (Join-Path $Root ".venv"), (Join-Path $Root "data"),
    (Join-Path $Root "runs"), (Join-Path $Root "checkpoints"))) {
    New-Item -ItemType Directory -Force -Path $d | Out-Null
}
Write-Host "Caches pinned under $Cache (TEMP=$env:TEMP)"
