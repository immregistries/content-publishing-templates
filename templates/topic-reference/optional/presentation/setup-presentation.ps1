$ErrorActionPreference = 'Stop'

# The shared templates: this project's own process/, or else the nearest
# _process/ in a parent folder, shared by the Topic References kept there.
# $process is relative to this folder, with forward slashes for Quarto.
$process = $null
if (Test-Path -LiteralPath (Join-Path (Get-Location) 'process\tools')) {
    $process = 'process'
} else {
    $up = ''
    $folder = Split-Path -Parent (Get-Location).Path
    while ($folder) {
        $up += '../'
        if (Test-Path -LiteralPath (Join-Path $folder '_process\tools')) {
            $process = "${up}_process"
            break
        }
        $folder = Split-Path -Parent $folder
    }
}
if (-not $process) {
    throw "Shared templates were not found: no process/ here and no _process/ in a parent folder. See Build in README.md."
}

if (-not (Test-Path .\.venv-pptx\Scripts\python.exe)) {
    $python = Get-Command python -ErrorAction Stop
    & $python.Source -m venv .venv-pptx
    if ($LASTEXITCODE -ne 0) {
        throw "Creating the PowerPoint environment failed."
    }
}

& .\.venv-pptx\Scripts\python.exe -m pip install -r "$process/requirements-pptx.txt"
if ($LASTEXITCODE -ne 0) {
    throw "Installing PowerPoint dependencies failed."
}

Write-Host "PowerPoint environment is ready."
