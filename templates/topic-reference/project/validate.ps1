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

if (-not (Test-Path "$process/tools/build_core_markdown.py")) {
    throw "Shared tools are missing from $process/. See Build in README.md."
}

$python = Get-Command python -ErrorAction Stop

& $python.Source "$process/tools/build_core_markdown.py" --assembly {{ASSEMBLY}}.qmd --check
if ($LASTEXITCODE -ne 0) {
    throw "Generated core Markdown is out of date."
}

& $python.Source "$process/tools/check_content.py" {{CONTENT_INCLUDES}}
if ($LASTEXITCODE -ne 0) {
    throw "Content checks failed."
}

Write-Host "Repository validation passed."
