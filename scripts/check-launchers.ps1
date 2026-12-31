# Parse only. Safe to run in Linux CI without a Windows machine or models.
$ErrorActionPreference = 'Stop'
foreach ($file in Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*.ps1') {
    $errors = $null
    $tokens = $null
    [void][Management.Automation.Language.Parser]::ParseFile($file.FullName, [ref]$tokens, [ref]$errors)
    if ($errors.Count) { throw ($errors | Out-String) }
}
foreach ($name in @('Setup','Start','Stop','Test')) {
    $batch = Get-Content -Raw -LiteralPath (Join-Path (Split-Path $PSScriptRoot) "$name.bat")
    if (!$batch.Contains('"%~dp0scripts\windows.ps1" -Action ' + $name) -or !$batch.Contains('exit /b %result%')) {
        throw "Invalid entry point $name"
    }
}
Write-Host 'Launcher syntax and entry points passed. Windows runtime is untested.'
