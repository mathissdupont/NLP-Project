param(
    [ValidateSet("cpu", "cuda", "mps")][string]$Device = "cpu",
    [switch]$AllowDownload,
    [string]$Dataset
)
$ErrorActionPreference = "Stop"
Push-Location -LiteralPath $PSScriptRoot
$names = @("PYTHONPATH", "PYTHONUTF8", "HF_HOME", "HF_HUB_OFFLINE", "HF_HUB_DISABLE_TELEMETRY",
           "TOKENIZERS_PARALLELISM", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS")
$before = @{}
foreach ($name in $names) { $before[$name] = [Environment]::GetEnvironmentVariable($name) }
try {
    $python = Join-Path $PSScriptRoot ".venv-ml/Scripts/python.exe"
    if (!(Test-Path -LiteralPath $python)) { throw "Missing .venv-ml. See docs/MATRIX.md." }
    $env:PYTHONPATH = "src"
    $env:PYTHONUTF8 = "1"
    $env:HF_HOME = Join-Path $PSScriptRoot ".cache/hf"
    $env:HF_HUB_DISABLE_TELEMETRY = "1"
    $env:HF_HUB_OFFLINE = "1"
    $env:TOKENIZERS_PARALLELISM = "false"
    $env:MKL_NUM_THREADS = "1"
    $env:OPENBLAS_NUM_THREADS = "1"
    $env:OMP_NUM_THREADS = "4"
    $options = @("-B", "-m", "turkish_morphology.matrix", "--device", $Device)
    if ($AllowDownload) {
        $env:HF_HUB_OFFLINE = "0"
        $options += "--allow-download"
    }
    if ($Dataset) { $options += @("--dataset", $Dataset) }
    & $python @options
    if ($LASTEXITCODE -ne 0) { throw "Matrix failed. Check the run directory." }
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $before[$name]) }
    Pop-Location
}
