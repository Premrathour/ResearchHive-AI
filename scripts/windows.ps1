# Windows PowerShell 5.1. Run in a dedicated process through the root batch files.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Setup','Start','Stop','Test')][string]$Action,
    [switch]$Dev,
    [switch]$NoBrowser
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$api = Join-Path $root 'apps\api'
$web = Join-Path $root 'apps\web'
$python = Join-Path $api '.venv\Scripts\python.exe'
$runtime = Join-Path $PSScriptRoot 'local_runtime.py'
$state = Join-Path $root '.hive'
$record = Join-Path $state 'instance.json'
$stamp = Join-Path $state 'ready'
$front = 'http://127.0.0.1:3000'
$back = 'http://127.0.0.1:8000'
$env:NEXT_TELEMETRY_DISABLED = '1'
$env:HF_HUB_OFFLINE = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:LANGSMITH_TRACING = 'false'
$env:UV_PYTHON_DOWNLOADS = 'never'
$env:UV_PROJECT_ENVIRONMENT = Join-Path $api '.venv'
$env:HF_HUB_DISABLE_IMPLICIT_TOKEN = '1'
$env:PYTHONUTF8 = '1'
$env:OLLAMA_NO_CLOUD = '1'

function Write-Step([string]$Message) {
    Write-Host $Message
    if ($Action -eq 'Setup') {
        # Only fixed progress messages, never transcripts, command output or .env values.
        Add-Content -LiteralPath (Join-Path $state 'setup.log') -Value "$(Get-Date -Format s) $Message"
    }
}
function Invoke-Checked([string]$Program) {
    & $Program @args
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE). See the output above." }
}
function Get-LockStamp {
    return ((Get-FileHash -LiteralPath (Join-Path $api 'uv.lock')).Hash +
        (Get-FileHash -LiteralPath (Join-Path $web 'package-lock.json')).Hash)
}
function Test-Ready {
    return ((Test-Path -LiteralPath $stamp) -and ((Get-Content -LiteralPath $stamp) -eq (Get-LockStamp)) -and
        (Test-Path -LiteralPath $python) -and (Test-Path -LiteralPath (Join-Path $root '.env')) -and
        (Test-Path -LiteralPath (Join-Path $web 'node_modules\next\dist\bin\next')) -and
        (Test-Path -LiteralPath (Join-Path $web '.next\BUILD_ID')))
}
function Test-Prerequisites {
    $missing = @()
    foreach ($name in @('git','uv','node','npm.cmd','ollama')) {
        if (!(Get-Command $name -CommandType Application -ErrorAction SilentlyContinue)) { $missing += $name }
    }
    if ($missing.Count) { throw "Missing: $($missing -join ', '). See docs\INSTALLATION.md for official installers." }
    & uv python find 3.11 --no-python-downloads | Out-Null
    if ($LASTEXITCODE) { throw 'Python 3.11 required. See docs\INSTALLATION.md.' }
    $version = & node -p 'process.versions.node'
    if ($LASTEXITCODE -or [version]$version -lt [version]'22.13.0') { throw 'Install Node.js 24 LTS. Minimum 22.13.' }
    Invoke-Checked npm.cmd --version
    $drive = Get-PSDrive -Name ([IO.Path]::GetPathRoot($root).Substring(0,1)) -ErrorAction SilentlyContinue
    if ($drive -and $null -ne $drive.Free -and $drive.Free -lt 5368709120) {
        Write-Warning 'Less than 5 GiB free on the project drive. Check space for packages, models and caches.'
    }
}
function Get-Configuration {
    $json = & $python $runtime
    if ($LASTEXITCODE) { throw 'Check .env, writable paths and the Python environment.' }
    $settings = $json | ConvertFrom-Json
    Write-Host "Provider $($settings.llm), model $($settings.model), embeddings $($settings.encoder), offline $($settings.offline)"
    if (!$settings.offline) { Write-Warning 'Internet search is enabled. Queries can leave the device.' }
    return $settings
}
function Read-Loopback([string]$Url) {
    $request = [Net.WebRequest]::Create($Url)
    $request.Proxy = $null
    $request.AllowAutoRedirect = $false
    $request.Timeout = 3000
    $request.ReadWriteTimeout = 3000
    try {
        $response = $request.GetResponse()
        try {
            if ([int]$response.StatusCode -ne 200) { return }
            $reader = [IO.StreamReader]::new($response.GetResponseStream())
            try { return $reader.ReadToEnd() } finally { $reader.Dispose() }
        } finally { $response.Dispose() }
    } catch [Net.WebException] { return }
}
function Test-LocalModel($Settings) {
    if ($Settings.llm -eq 'mock') { Write-Warning 'Explicit mock inference active.'; return }
    $url = "$($Settings.origin)/api/tags"
    $tags = Read-Loopback $url
    if (!$tags -and $Settings.origin -in @('http://localhost:11434','http://127.0.0.1:11434')) {
        Write-Step 'Waiting for the local Ollama server. It will remain available after Stop.'
        $env:OLLAMA_HOST = '127.0.0.1:11434'
        Start-Process -FilePath (Get-Command ollama.exe).Source -ArgumentList 'serve' -WindowStyle Hidden
        foreach ($attempt in 1..20) {
            Start-Sleep -Seconds 1
            $tags = Read-Loopback $url
            if ($tags) { break }
        }
    }
    if (!$tags) { throw 'Ollama unreachable. Check the local daemon and OLLAMA_BASE_URL.' }
    if (@(($tags | ConvertFrom-Json).models.name) -notcontains $Settings.model) {
        throw "Missing $($Settings.model). Check ollama list and LLM_MODEL. No model was downloaded."
    }
    Write-Step 'Ollama lists the configured model. Inference has not been tested.'
}
function Test-Encoder($Settings) {
    if ($Settings.encoder -eq 'mock') { Write-Warning 'Mock keyword hashing selected in configuration.'; return }
    & $python -m app.rag.smoke
    if (!$LASTEXITCODE) { return }
    if ($Action -ne 'Setup') { throw 'CPU embedding check failed. Run Setup.bat.' }
    $answer = Read-Host 'BGE unavailable. Download BAAI/bge-small-en-v1.5 (about 130 MB, free, Hugging Face) to your cache once? [y/N]'
    if ($answer -notin @('y','yes')) { throw 'Download declined. Setup paused. Rerun Setup after caching BGE.' }
    $env:HF_HUB_OFFLINE = '0'
    try {
        Invoke-Checked (Join-Path $api '.venv\Scripts\hf.exe') download BAAI/bge-small-en-v1.5 --include '*.json' --include 'vocab.txt' --include 'model.safetensors'
    } finally { $env:HF_HUB_OFFLINE = '1' }
    Invoke-Checked $python -m app.rag.smoke
}

function Get-Owner {
    if (!(Test-Path -LiteralPath $record)) { return }
    $owner = Get-Content -Raw -LiteralPath $record | ConvertFrom-Json
    if ($owner.token -cnotmatch '^[a-f0-9]{32}$') { throw 'Invalid launcher record. See docs\TROUBLESHOOTING.md.' }
    $processId = [int]$owner.processId
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $processId"
    if ($process -and $process.CreationDate.ToUniversalTime().Ticks.ToString() -eq $owner.created) {
        if (!$process.CommandLine -or !$process.CommandLine.Contains($runtime) -or
            !$process.CommandLine.Contains("--serve $($owner.token)") -or $process.Name -ne 'python.exe') {
            throw 'Cannot confirm launcher ownership. No process was stopped.'
        }
        return $owner
    }
    Remove-Item -LiteralPath $record
    Write-Host 'Cleared a stale launcher record. No process was signalled.'
}
function Stop-Workspace {
    $owner = Get-Owner
    if (!$owner) { Write-Host 'No managed services running.'; return }
    $flag = Join-Path $state "$($owner.token).stop"
    [IO.File]::WriteAllText($flag, 'stop')
    foreach ($attempt in 1..60) {
        Start-Sleep -Milliseconds 500
        if (!(Get-Process -Id $owner.processId -ErrorAction SilentlyContinue)) {
            Remove-Item -LiteralPath $record,$flag
            Write-Host 'Workspace stopped. Ollama and persistent data were left in place.'
            return
        }
    }
    throw 'Shutdown still pending. Check .hive logs before retrying Stop. No forced process kill.'
}
function Assert-Idle {
    if (Get-Owner) { throw 'This workspace is already started. Use Stop.bat first.' }
    foreach ($port in 8000,3000) {
        $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $port)
        $listener.ExclusiveAddressUse = $true
        try { $listener.Start() } catch { throw "Port $port unavailable. Close its owner before retrying." }
        finally { $listener.Stop() }
    }
}
function Install-Workspace {
    Write-Step 'Checking prerequisites and available storage.'
    Test-Prerequisites
    $existing = Test-Ready
    Set-Content -LiteralPath $stamp -Value 'setup-in-progress'
    $config = Join-Path $root '.env'
    if (!(Test-Path -LiteralPath $config)) { [IO.File]::Copy((Join-Path $root '.env.example'), $config, $false) }
    Write-Step 'Syncing locked Python 3.11 dependencies with CPU Torch. First setup can take several minutes.'
    Invoke-Checked uv sync --locked --extra bge --python 3.11
    $settings = Get-Configuration
    Test-LocalModel $settings
    Write-Step 'Checking cached embeddings.'
    Test-Encoder $settings
    if (!$existing) {
        Write-Step 'Installing locked web dependencies.'
        Invoke-Checked npm.cmd --prefix $web ci --no-audit --no-fund
    }
    Write-Step 'Preparing the production web build.'
    Invoke-Checked npm.cmd --prefix $web run build
    Write-Step 'Applying database migrations and checking the schema.'
    Invoke-Checked $python -m alembic upgrade head
    Invoke-Checked $python -m alembic check
    Set-Content -LiteralPath $stamp -Value (Get-LockStamp)
    Write-Step 'Setup complete. Configuration retained, storage initialized and web build ready. Double-click Start.bat.'
}
function Start-Workspace {
    if (!(Test-Ready)) { throw 'Missing setup files or changed locks. Run Setup.bat.' }
    $settings = Get-Configuration
    Test-LocalModel $settings
    Test-Encoder $settings
    Invoke-Checked $python -m alembic upgrade head
    $token = [guid]::NewGuid().ToString('N')
    $arguments = "-u `"$runtime`" --serve $token"
    if ($Dev) { $arguments += ' --dev' }
    $proc = Start-Process -FilePath $python -WorkingDirectory $api -ArgumentList $arguments -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $state 'server.log') -RedirectStandardError (Join-Path $state 'server-error.log')
    try {
        $info = Get-CimInstance Win32_Process -Filter "ProcessId = $($proc.Id)"
        if (!$info) { throw 'Launcher exited. See .hive\server-error.log.' }
        $owner = @{ token=$token; processId=$proc.Id; created=$info.CreationDate.ToUniversalTime().Ticks.ToString() }
        $owner | ConvertTo-Json | Set-Content -LiteralPath $record
        if (!(Get-Owner)) { throw 'Launcher exited before startup.' }
        $limit = [DateTime]::UtcNow.AddSeconds(120)
        do {
            if ($proc.HasExited) { throw 'Launcher exited. See .hive\server-error.log.' }
            $health = Read-Loopback "$back/api/v1/health"
            if ($health -and ($health | ConvertFrom-Json).database -eq 'connected') {
                $page = Read-Loopback "$front/"
                if ($page -match 'ResearchHive' -and (Read-Loopback "$front/api/v1/health")) {
                    if ($proc.HasExited) { throw 'Server exited during startup.' }
                    Write-Host "Ready. App $front   API $back/docs   Ollama $($settings.origin)"
                    if (!$NoBrowser) {
                        try { Start-Process $front } catch { Write-Warning "Open $front manually." }
                    }
                    return
                }
            }
            Start-Sleep -Seconds 1
        } while ([DateTime]::UtcNow -lt $limit)
        throw 'Startup timed out. Check .hive\server-error.log and ports 3000 and 8000.'
    } catch {
        [IO.File]::WriteAllText((Join-Path $state "$token.stop"), 'stop')
        throw
    }
}
function Invoke-Verification {
    $choices = @('Environment','Ollama','Generation','Pdf','Retrieval','Verification','Compare','Evaluate','Full')
    Write-Host @'
Offline tests use qwen2.5:3b on local port 11434 and cached CPU BGE.
1  Environment and CPU encoder
2  Ollama connectivity and model tag
3  Backend text generation and structured JSON validation
4  Offline PDF research and citation smoke
5  Retrieval evaluation
6  Claim verification evaluation
7  Direct vs single RAG vs graph
8  Complete smoke evaluation (3 cases)
9  Full evaluation (24 cases, potentially hours on a local 3B model)
'@
    $choice = Read-Host 'Choose 1-9'
    if ($choice -notmatch '^[1-9]$') { throw 'No test selected.' }
    $task = $choices[[int]$choice - 1]
    $full = $task -eq 'Full'
    if ($full) {
        if ((Read-Host 'This can take a long time. Run all 24 cases? [y/N]') -notin @('y','yes')) { return }
        $task = 'Evaluate'
    }
    & (Join-Path $PSScriptRoot 'day5.ps1') -Action $task -Full:$full
    Write-Host "Completed $task. Inspect the output for actual measurements."
}

[IO.Directory]::CreateDirectory($state) | Out-Null
$lock = $null
try {
    $lockName = if ($Action -eq 'Test') { 'verification.lock' } else { 'launcher.lock' }
    try { $lock = [IO.File]::Open((Join-Path $state $lockName), 'OpenOrCreate', 'ReadWrite', 'None') }
    catch { throw 'Another launcher is busy or .hive is not writable.' }
    Set-Location -LiteralPath $api
    switch ($Action) {
        'Setup' { Assert-Idle; Install-Workspace }
        'Start' { Assert-Idle; Start-Workspace }
        'Stop'  { Stop-Workspace }
        'Test'  { Invoke-Verification }
    }
} catch {
    Write-Step 'Operation failed. Check the last step and docs\TROUBLESHOOTING.md.'
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
} finally {
    if ($lock) { $lock.Dispose() }
}
