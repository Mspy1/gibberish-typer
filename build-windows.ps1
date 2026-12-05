param(
    [string]$Python = "python",
    [string]$OutputDirectory = (Join-Path $PSScriptRoot "dist")
)

$ErrorActionPreference = "Stop"
$scratch = Join-Path ([System.IO.Path]::GetTempPath()) ("gibberish-typer-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $scratch | Out-Null

& $Python -m PyInstaller --onefile --windowed --noupx --name GibberishTyper `
    --icon (Join-Path $PSScriptRoot "gibberish.ico") `
    --hidden-import pynput.keyboard._win32 --hidden-import pynput.mouse._win32 `
    --distpath $OutputDirectory --workpath (Join-Path $scratch "build") --specpath $scratch `
    (Join-Path $PSScriptRoot "gibberish_typer.py")
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed. Build files are in $scratch."
}
