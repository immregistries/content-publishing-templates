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

# Keep Quarto's user cache inside the project so builds also work in restricted
# or service accounts that cannot write to the normal Windows profile cache.
$env:LOCALAPPDATA = Join-Path (Get-Location) '.quarto\local-app-data'
New-Item -ItemType Directory -Force -Path $env:LOCALAPPDATA | Out-Null
# In a workspace kept in a synced folder, ask Dropbox not to sync the cache, and
# keep Python from writing caches beside the shared tools. Harmless elsewhere.
try { Set-Content -LiteralPath .quarto -Stream com.dropbox.ignored -Value 1 -ErrorAction Stop } catch {}
$env:PYTHONDONTWRITEBYTECODE = '1'

if (-not (Test-Path "$process/templates/word/aira-reference-document.docx")) {
    throw "Shared templates are missing from $process/. See Build in README.md."
}

$python = Get-Command python -ErrorAction Stop
& $python.Source "$process/tools/build_core_markdown.py" --assembly {{ASSEMBLY}}.qmd
if ($LASTEXITCODE -ne 0) {
    throw "Core Markdown generation failed with exit code $LASTEXITCODE."
}

# The outputs are built in a folder outside the project and copied to output/
# at the end, so a synced folder such as Dropbox cannot lock a file mid-build.
$build = & $python.Source "$process/tools/build_folder.py" start
if ($LASTEXITCODE -ne 0) {
    throw "Preparing the build folder failed with exit code $LASTEXITCODE."
}
$out = "$build/output"

# The primary infographic is drawn first so the Word document and the guide can
# both include it. Drawing it needs an installed Chrome or Edge.
& $python.Source "$process/tools/build_infographic.py" --output-dir $out
if ($LASTEXITCODE -ne 0) {
    throw "Building the primary infographic failed with exit code $LASTEXITCODE."
}

# Change markers for the current version are shown; older ones are not.
$changeVersion = & $python.Source "$process/tools/change_markers.py" --current-version
if ($LASTEXITCODE -ne 0) {
    throw "Finding the current version for change markers failed with exit code $LASTEXITCODE."
}

& $python.Source "$process/tools/build_folder.py" render --process $process -M "change-version:$changeVersion"
if ($LASTEXITCODE -ne 0) {
    throw "Quarto build failed with exit code $LASTEXITCODE."
}

& $python.Source "$process/tools/apply_word_table_style.py" "$out/{{ASSEMBLY}}.docx"
if ($LASTEXITCODE -ne 0) {
    throw "Applying the Word table style failed with exit code $LASTEXITCODE."
}

& $python.Source "$process/tools/insert_word_infographic.py" "$out/{{ASSEMBLY}}.docx" --image "$out/infographic.png"
if ($LASTEXITCODE -ne 0) {
    throw "Placing the infographic in the Word document failed with exit code $LASTEXITCODE."
}

& $python.Source "$process/tools/build_guide.py" --assembly {{ASSEMBLY}}.qmd --output "$out/guide/index.html"
if ($LASTEXITCODE -ne 0) {
    throw "Building the web guide failed with exit code $LASTEXITCODE."
}

& $python.Source "$process/tools/build_folder.py" finish
if ($LASTEXITCODE -ne 0) {
    throw "Copying the outputs to output/ failed with exit code $LASTEXITCODE."
}

Write-Host "Built the core document, primary infographic, and web guide in output/. {{BUILD_MESSAGE}}"
