[CmdletBinding()]
param(
    [switch]$SkipDemo,
    [switch]$Coverage
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("agentstatebench-verify-" + [guid]::NewGuid())

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)][string]$Command,
        [Parameter(Mandatory = $false)][string[]]$Arguments = @()
    )

    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Command failed with exit code $LASTEXITCODE"
    }
}

Push-Location $repoRoot
try {
    New-Item -ItemType Directory -Path $tempRoot -Force | Out-Null

    Write-Host "Running Ruff..."
    Invoke-Checked "ruff" @("check", ".")

    Write-Host "Running tests..."
    if ($Coverage) {
        Invoke-Checked "python" @("-m", "pytest", "--cov=agentstatebench", "--cov-report=term-missing")
    }
    else {
        Invoke-Checked "python" @("-m", "pytest")
    }

    if (-not $SkipDemo) {
        Write-Host "Running isolated demo..."
        $jsonPath = Join-Path $tempRoot "demo.json"
        $htmlPath = Join-Path $tempRoot "demo.html"
        Invoke-Checked "python" @(
            "-m", "agentstatebench", "demo",
            "--output", $jsonPath,
            "--html-output", $htmlPath
        )
        if (-not (Test-Path -LiteralPath $jsonPath)) {
            throw "Demo JSON report was not created: $jsonPath"
        }
        if (-not (Test-Path -LiteralPath $htmlPath)) {
            throw "Demo HTML report was not created: $htmlPath"
        }
    }

    Write-Host "Verification passed."
}
finally {
    if (Test-Path -LiteralPath $tempRoot) {
        Remove-Item -LiteralPath $tempRoot -Recurse -Force
    }
    Pop-Location
}
