# Run in a dedicated PowerShell process. No installers, model pulls or remote APIs.
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateSet('Environment','Ollama','Generation','Pdf','Retrieval','Verification','Compare','Evaluate','Start')]
    [string]$Action,
    [switch]$Full,
    [ValidateRange(1,10)][int]$Repeat = 1
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$api = Join-Path $root 'apps\api'
$web = Join-Path $root 'apps\web'
$python = Join-Path $api '.venv\Scripts\python.exe'
$env:LLM_PROVIDER = 'ollama'
$env:LLM_MODEL = 'qwen2.5:3b'
$env:OLLAMA_BASE_URL = 'http://localhost:11434'
$env:LLM_CONTEXT_TOKENS = '4096'
$env:LLM_MAX_TOKENS = '512'
$env:LLM_CONCURRENCY = '1'
$env:OFFLINE_MODE = 'true'
$env:HF_HUB_OFFLINE = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:EMBEDDING_PROVIDER = 'bge'
$env:EMBEDDING_DEVICE = 'cpu'
$env:NEXT_TELEMETRY_DISABLED = '1'

function Invoke-HivePython {
    & $python @args
    if ($LASTEXITCODE -ne 0) { throw "Python failed with exit code $LASTEXITCODE. See output above." }
}
function Test-HiveOllama {
    Invoke-HivePython -m app.research.verify_local --check tags
    Write-Output "Model listed on loopback: $env:LLM_MODEL"
}

if (!(Test-Path $python)) { throw 'Missing Python environment. Run uv sync --project apps/api --locked --extra bge.' }
Push-Location $api
try {
    switch ($Action) {
        'Environment' {
            Get-Command -Name @('uv','node','npm.cmd','ollama') | Select-Object -Property @('Name','Source')
            Invoke-HivePython -c 'import sys,torch,fastapi,langgraph,pymupdf,sentence_transformers,qdrant_client; print(sys.version,torch.__version__); sys.exit(0 if sys.version_info[:2]==(3,11) and torch.version.cuda is None else 1)'
            Invoke-HivePython -m app.rag.smoke
            if (!(Test-Path (Join-Path $web 'node_modules\next'))) { throw 'Run npm.cmd --prefix apps/web ci first.' }
        }
        'Ollama' { Test-HiveOllama }
        'Generation' { Invoke-HivePython -m app.research.verify_local --check generation }
        'Pdf' { Invoke-HivePython -m app.research.verify_local }
        'Start' {
            Test-HiveOllama
            Invoke-HivePython -m alembic upgrade head
            Start-Process -WorkingDirectory $web -FilePath 'npm.cmd' -ArgumentList 'run','dev'
            Invoke-HivePython -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
        }
        default {
            if ($Action -ne 'Retrieval') { Test-HiveOllama }
            $suite = @{ Retrieval='retrieval'; Verification='verify'; Compare='compare'; Evaluate='all' }
            $options = @((Join-Path $root 'scripts\evaluate.py'), '--mode','local','--suite',$suite[$Action], '--repeat', $Repeat)
            if ($Full) { $options += '--full' }
            $results = Join-Path $root 'ml\evaluation\results'
            $local = Join-Path $results 'local'
            if (Test-Path -LiteralPath $local) {
                $archive = Join-Path $results ("archive\" + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
                [IO.Directory]::CreateDirectory($archive) | Out-Null
                Copy-Item -LiteralPath $local -Destination $archive -Recurse
                Write-Host "Previous evaluation copied to $archive"
            }
            Write-Host "Evaluation output directory: $local"
            Invoke-HivePython @options
        }
    }
} finally {
    Pop-Location
}
