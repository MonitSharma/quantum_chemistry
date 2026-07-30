param(
    [string]$ConfigHash = "de9834ee2df174a7b0c34a9a17ebafccefbc9dcb098591643462cdd1071607f6",
    [int]$SampleCsfs = 100000,
    [double]$CsfCutoff = 0.0001,
    [switch]$AnalysisOnly,
    [string[]]$Sizes = @("12q")
)

$ErrorActionPreference = "Stop"
$RepoWindows = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Drive = $RepoWindows.Substring(0, 1).ToLowerInvariant()
$RepoTail = $RepoWindows.Substring(2).Replace("\", "/")
$RepoWsl = "/mnt/${Drive}${RepoTail}"
$ResultWsl = "$RepoWsl/results/n2_3p0_gaopt_s24_20260724T093411Z/R3p0000/gaopt_seed1234/result.json"
$FcidumpWsl = "/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/hamiltonians/n2_ccpvdz/n2_3-00_14e_28o.fcidump"
$ScratchWsl = "/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/scratch"
$ArtifactsWsl = "/home/monitsharma/n2-local/retained_mps_analysis"
$Block2Python = "/home/monitsharma/.venv-block2/bin/python"

Write-Host "Running guarded retained-MPS analysis in WSL..."
wsl env OMP_NUM_THREADS=8 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 `
    $Block2Python "$RepoWsl/chemistry/validate/run_n2_analysis.py" `
    --results-dir $ResultWsl `
    --fcidump $FcidumpWsl `
    --scratch $ScratchWsl `
    --expected-config-hash $ConfigHash `
    --sample-csfs $SampleCsfs `
    --csf-cutoff $CsfCutoff `
    --downfold-sizes @Sizes `
    --out-dir $ArtifactsWsl
if ($LASTEXITCODE -ne 0) {
    throw "Retained-MPS analysis failed with exit code $LASTEXITCODE"
}

if ($AnalysisOnly) {
    $ArtifactsWindows = $ArtifactsWsl.Replace("/", "\")
    Write-Host "Analysis complete: \\wsl$\Ubuntu$ArtifactsWindows"
    exit 0
}

$SizeArgs = @()
foreach ($Size in $Sizes) {
    $SizeArgs += $Size
}
Write-Host "Running the local sampler tournament for: $($Sizes -join ', ')"
wsl env OMP_NUM_THREADS=8 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 `
    $Block2Python "$RepoWsl/chemistry/reduced/run_n2_tournament.py" `
    --analysis-dir $ArtifactsWsl `
    --sizes @SizeArgs
if ($LASTEXITCODE -ne 0) {
    throw "N2 tournament failed with exit code $LASTEXITCODE"
}

$ArtifactsWindows = $ArtifactsWsl.Replace("/", "\")
Write-Host "Pipeline complete. WSL artifacts: \\wsl$\Ubuntu$ArtifactsWindows"
