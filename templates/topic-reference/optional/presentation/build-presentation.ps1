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

$python = '.\.venv-pptx\Scripts\python.exe'
if (-not (Test-Path $python)) {
    throw "PowerPoint environment is missing. Run setup-presentation.ps1 first."
}

& $python "$process/tools/build_rapid_presentation.py" `
    --template "$process/templates/powerpoint/AIRA Rapid Presentation Template.pptx" `
    --source '.\products\presentation\slides.json' `
    --output '.\output\{{ID}}-review.pptx'

if ($LASTEXITCODE -ne 0) {
    throw "PowerPoint generation failed with exit code $LASTEXITCODE."
}

Write-Host "Built output/{{ID}}-review.pptx."
