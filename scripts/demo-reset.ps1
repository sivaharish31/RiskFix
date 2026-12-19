<#
.SYNOPSIS
  One-command reset-and-seed for the RiskFix demo, with per-step assertions.

.DESCRIPTION
  Uploads the three Nexora demo documents in the one order that makes the story work
  (2024 audit -> 2025 remediation -> 2026 audit), prints the findings table after each
  upload, and ASSERTS what each step must establish. Retries an upload up to twice if
  extraction did not complete, then fails loudly. Exits non-zero with a readable message
  on any failure. It never reports success on a state it did not verify.

  Target: Windows PowerShell 5.1. No PowerShell 7 features are used: uploads go through
  curl.exe (ships with Windows 10/11), not Invoke-RestMethod -Form. This file must stay
  ASCII-only: 5.1 reads a BOM-less script as the ANSI code page and mangles anything else.

.PARAMETER Clean
  Stop whatever listens on the backend port, delete the H2 database files, start the
  backend (h2 profile) and wait for it. The switch IS the confirmation: nothing is killed
  or deleted without it. If H2_FILE is set, that file is used instead of backend\data\riskfix.*

.PARAMETER BackendUrl
  Default http://localhost:8080

.PARAMETER AiUrl
  Default http://localhost:8000 (only used to read the bank id and name a failing service)

.NOTES
  -Clean empties the BACKEND database only. The Hindsight bank is cumulative and cannot
  be rewound: re-uploads add to it. See content/DEMO-SCRIPT.md, "What reset does not reset".

.EXAMPLE
  .\scripts\demo-reset.ps1 -Clean
  .\scripts\demo-reset.ps1
#>
[CmdletBinding()]
param(
    [switch]$Clean,
    [string]$BackendUrl = 'http://localhost:8080',
    [string]$AiUrl      = 'http://localhost:8000'
)

$ErrorActionPreference = 'Stop'

$RepoRoot   = Split-Path -Parent $PSScriptRoot
$DemoData   = Join-Path $RepoRoot 'ai-memory\demo-data'
$BackendDir = Join-Path $RepoRoot 'backend'
$BackendUrl = $BackendUrl.TrimEnd('/')
$AiUrl      = $AiUrl.TrimEnd('/')

# Retries AFTER the first attempt. The issue allows two; fixed so the script is predictable.
$MaxRetries    = 2
$UploadTimeout = 240   # seconds per upload attempt: Gemini extraction + memory writes
$GoldenQuestion = 'Did we have any previous problems with access control, and are they resolved?'

# ---------------------------------------------------------------------------------------
# The seed order is load-bearing and deliberately NOT a parameter.
# Each step lists what it must establish. 'Fresh' is asserted when the database was empty
# at the start; 'Final' is asserted instead when it was not (see Get-StepExpectation).
# ---------------------------------------------------------------------------------------
function New-F($sev, $status, $year, $control) {
    return @{ severity = $sev; status = $status; year = $year; control = $control }
}

$Steps = @(
    @{
        Number = 1
        File   = 'nexora-audit-2024.pdf'
        Type   = 'application/pdf'
        Label  = '2024 audit'
        Establishes = [ordered]@{
            'FIND-001' = (New-F 'HIGH'   'OPEN' 2024 'AC-01')
            'FIND-002' = (New-F 'HIGH'   'OPEN' 2024 'BR-04')
            'FIND-003' = (New-F 'MEDIUM' 'OPEN' 2024 'DR-02')
        }
    },
    @{
        Number = 2
        File   = 'nexora-remediation-2025.pdf'
        Type   = 'application/pdf'
        Label  = '2025 remediation report'
        Establishes = [ordered]@{
            'FIND-001' = (New-F 'HIGH'   'REMEDIATED'  2025 'AC-01')
            'FIND-002' = (New-F 'HIGH'   'IN_PROGRESS' 2025 'BR-04')
            'FIND-003' = (New-F 'MEDIUM' 'IN_PROGRESS' 2025 'DR-02')
        }
        # Control evidence as reported by /api/controls. NOTE: these three values are
        # also what the backend seeds at startup, so this guards against a wiped or
        # drifted controls table rather than proving the DOCX was read. The DOCX is
        # proven by the finding statuses above.
        Evidence = [ordered]@{
            'AC-01' = 'VERIFIED'
            'BR-04' = 'PENDING_VERIFICATION'
            'DR-02' = 'MISSING'
        }
    },
    @{
        Number = 3
        File   = 'nexora-audit-2026.pdf'
        Type   = 'application/pdf'
        Label  = '2026 audit'
        Establishes = [ordered]@{
            'FIND-007' = (New-F 'CRITICAL' 'OPEN' 2026 'BR-04')
            'FIND-008' = (New-F 'HIGH'     'OPEN' 2026 'DR-02')
            'FIND-009' = (New-F 'LOW'      'OPEN' 2026 'AC-01')
        }
    }
)

$ExpectedRecurring = @('AC-01', 'BR-04', 'DR-02')

# ---------------------------------------------------------------------------------------
# Output and failure helpers
# ---------------------------------------------------------------------------------------
function Write-Step($msg) { Write-Host ''; Write-Host ('== ' + $msg) -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host ('   OK   ' + $msg) -ForegroundColor Green }
function Write-Info($msg) { Write-Host ('   ' + $msg) }
function Write-Warn($msg) { Write-Host ('   WARN ' + $msg) -ForegroundColor Yellow }

function Stop-Demo($msg) {
    Write-Host ''
    Write-Host ('FAILED: ' + $msg) -ForegroundColor Red
    Write-Host 'The demo is NOT in a verified state. Do not present from it.' -ForegroundColor Red
    exit 1
}

function Get-Json($url, $timeoutSec) {
    return Invoke-RestMethod -Uri $url -Method Get -TimeoutSec $timeoutSec
}

# Windows PowerShell 5.1 hands a JSON array back as ONE object (PowerShell 7 unrolls it),
# so @(Invoke-RestMethod ...) can be an array holding an array. Flatten explicitly and
# emit the items one by one, so @(Get-JsonList ...) is right on both versions.
function Get-JsonList($url, $timeoutSec) {
    $r = Get-Json $url $timeoutSec
    foreach ($item in @($r)) {
        if ($item -is [System.Array]) {
            foreach ($inner in $item) { $inner }
        } elseif ($null -ne $item) {
            $item
        }
    }
}

# ---------------------------------------------------------------------------------------
# -Clean: stop the backend, delete the H2 files, start it again, wait for it to answer
# ---------------------------------------------------------------------------------------
function Get-H2Files {
    if ($env:H2_FILE) {
        $base = $env:H2_FILE
        return @("$base.mv.db", "$base.trace.db", "$base.lock.db")
    }
    $data = Join-Path $BackendDir 'data'
    if (-not (Test-Path $data)) { return @() }
    return @(Get-ChildItem -Path $data -Filter 'riskfix.*' -File | ForEach-Object { $_.FullName })
}

function Invoke-Clean {
    Write-Step '-Clean: reset the backend database'

    $uri  = [Uri]$BackendUrl
    $port = $uri.Port

    $listeners = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue)
    foreach ($pid_ in ($listeners | ForEach-Object { $_.OwningProcess } | Select-Object -Unique)) {
        $p = Get-Process -Id $pid_ -ErrorAction SilentlyContinue
        $name = if ($p) { $p.ProcessName } else { 'unknown' }
        Write-Info "Stopping PID $pid_ ($name) listening on port $port"
        # /T kills the whole tree so a Maven parent does not respawn or hold the file open
        & taskkill.exe /PID $pid_ /T /F | Out-Null
    }
    if ($listeners.Count -gt 0) {
        $deadline = (Get-Date).AddSeconds(20)
        while ((Get-Date) -lt $deadline) {
            if (@(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue).Count -eq 0) { break }
            Start-Sleep -Milliseconds 500
        }
        if (@(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue).Count -gt 0) {
            Stop-Demo "Port $port is still in use after stopping the backend. Close whatever holds it and re-run."
        }
    } else {
        Write-Info "Nothing was listening on port $port"
    }

    $files = Get-H2Files
    if ($files.Count -eq 0) { Write-Info 'No H2 database files found (already clean)' }
    foreach ($f in $files) {
        if (Test-Path $f) {
            Remove-Item -LiteralPath $f -Force
            Write-Info "Deleted $f"
        }
    }

    $mvnw = Join-Path $BackendDir 'mvnw.cmd'
    if (-not (Test-Path $mvnw)) { Stop-Demo "Cannot find $mvnw" }
    $afunix = Join-Path $BackendDir 'target\afunix'
    $logOut = Join-Path $BackendDir 'target\demo-reset-backend.out.log'
    $logErr = Join-Path $BackendDir 'target\demo-reset-backend.err.log'
    New-Item -ItemType Directory -Force -Path (Split-Path $logOut) | Out-Null

    # Same command as docs/RUN-LOCAL.md. The unixdomain flag is required on some Windows
    # profiles (8.3 short temp paths) and harmless elsewhere.
    $mvnArgs = @(
        '-f', ('"' + (Join-Path $BackendDir 'pom.xml') + '"'),
        'spring-boot:run',
        '"-Dspring-boot.run.profiles=h2"',
        ('"-Dspring-boot.run.jvmArguments=-Djdk.net.unixdomain.tmpdir=' + $afunix + '"')
    )
    Write-Info 'Starting the backend (h2 profile); output goes to backend\target\demo-reset-backend.*.log'
    $proc = Start-Process -FilePath $mvnw -ArgumentList $mvnArgs -WorkingDirectory $RepoRoot `
        -WindowStyle Hidden -RedirectStandardOutput $logOut -RedirectStandardError $logErr -PassThru

    $deadline = (Get-Date).AddSeconds(240)
    $up = $false
    while ((Get-Date) -lt $deadline) {
        if ($proc.HasExited) {
            Stop-Demo "The backend process exited with code $($proc.ExitCode) while starting. See $logOut and $logErr"
        }
        try {
            $h = Get-Json "$BackendUrl/api/health" 5
            if ($h) { $up = $true; break }
        } catch { }
        Start-Sleep -Seconds 3
    }
    if (-not $up) { Stop-Demo "The backend did not answer $BackendUrl/api/health within 240 s. See $logOut" }
    Write-Ok 'Backend is answering'
}

# ---------------------------------------------------------------------------------------
# Health: name WHICH dependency is down, then stop
# ---------------------------------------------------------------------------------------

function Test-Health {
    Write-Step 'Health'

    try {
        $ai = Get-Json "$AiUrl/health" 10
    } catch {
        Stop-Demo "AI service is not reachable at $AiUrl/health. Start the AI & memory service."
    }

    if ($ai.bankId -ne 'nexora-demo-v3') {
        Stop-Demo "Wrong Hindsight bank: '$($ai.bankId)'. Expected 'nexora-demo-v3'."
    }

    if (-not $ai.geminiReachable) {
        Stop-Demo 'Gemini is not reachable.'
    }

    if (-not $ai.hindsightReachable) {
        Stop-Demo 'Hindsight is not reachable.'
    }

    foreach ($name in @('extraction', 'memory', 'answer')) {
        if ($ai.config.stubs.$name -ne $false) {
            Stop-Demo "Stub '$name' is enabled. All three stubs must be false."
        }
    }

    try {
        $h = Get-Json "$BackendUrl/api/health" 10
    } catch {
        Stop-Demo "Backend is not reachable at $BackendUrl/api/health. Start it, or re-run with -Clean."
    }

    if ($h.status -ne 'UP') {
        Stop-Demo "Backend reports status '$($h.status)', expected UP."
    }

    if ($h.aiService -ne 'UP') {
        Stop-Demo "Backend reports AI service status '$($h.aiService)', expected UP."
    }

    if ($h.hindsight -ne 'UP') {
        Stop-Demo "Backend reports Hindsight status '$($h.hindsight)', expected UP."
    }

    Write-Ok "backend=UP  aiService=UP  hindsight=UP  bank=$($ai.bankId)  stubs=OFF"
}


# ---------------------------------------------------------------------------------------
# Findings: fetch, print, assert
# ---------------------------------------------------------------------------------------
function Get-Findings {
    return @(Get-JsonList "$BackendUrl/api/findings" 30)
}

function Show-Findings($findings) {
    $rows = @($findings | Sort-Object code)
    if ($rows.Count -eq 0) { Write-Info '(no findings)'; return }
    # Plain -f formatting rather than Format-Table: it renders the same in every host.
    Write-Host ('   {0,-9} {1,-7} {2,-9} {3,-12} {4}' -f 'CODE', 'CONTROL', 'SEVERITY', 'STATUS', 'YEAR')
    foreach ($f in $rows) {
        Write-Host ('   {0,-9} {1,-7} {2,-9} {3,-12} {4}' -f $f.code, $f.controlCode, $f.severity, $f.status, $f.auditYear)
    }
}

# Test-Findings and Test-Evidence emit one string per problem and nothing when all is well.
# Call them as @(Test-Findings ...) to get an array (empty = pass).
function Test-Findings($findings, $expected) {
    foreach ($code in $expected.Keys) {
        $want = $expected[$code]
        $got  = $findings | Where-Object { $_.code -eq $code } | Select-Object -First 1
        if (-not $got) { "$code is missing"; continue }
        if ("$($got.severity)"    -ne $want.severity)  { "$code severity is '$($got.severity)', expected '$($want.severity)'" }
        if ("$($got.status)"      -ne $want.status)    { "$code status is '$($got.status)', expected '$($want.status)'" }
        if ("$($got.auditYear)"   -ne "$($want.year)") { "$code year is '$($got.auditYear)', expected '$($want.year)'" }
        if ("$($got.controlCode)" -ne $want.control)   { "$code control is '$($got.controlCode)', expected '$($want.control)'" }
    }
}

function Test-Evidence($expected) {
    $controls = @(Get-JsonList "$BackendUrl/api/controls" 30)
    foreach ($code in $expected.Keys) {
        $got = $controls | Where-Object { $_.code -eq $code } | Select-Object -First 1
        if (-not $got) { "control $code is missing"; continue }
        if ("$($got.evidenceStatus)" -ne $expected[$code]) {
            "control $code evidence is '$($got.evidenceStatus)', expected '$($expected[$code])'"
        }
    }
}

# ---------------------------------------------------------------------------------------
# Upload through curl.exe (Windows PowerShell 5.1 has no Invoke-RestMethod -Form)
# ---------------------------------------------------------------------------------------
function Send-Document($path, $contentType) {
    $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
    if (-not $curl) { Stop-Demo 'curl.exe was not found. It ships with Windows 10/11; check your PATH.' }
    $form = 'file=@' + $path + ';type=' + $contentType
    # Windows PowerShell 5.1 turns native stderr into a terminating error under 'Stop';
    # relax it for this one call and judge by the exit code instead.
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $raw = & curl.exe --silent --show-error --max-time $UploadTimeout -F $form "$BackendUrl/api/documents/upload" 2>&1
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prev
    }
    $text = ($raw | Out-String).Trim()
    if ($code -ne 0) { throw "curl.exe exit code $code : $text" }
    try { return ($text | ConvertFrom-Json) }
    catch { throw "Upload did not return JSON: $text" }
}

function Invoke-Seed($step, $freshStart) {
    $path = Join-Path $DemoData $step.File
    if (-not (Test-Path $path)) { Stop-Demo "Demo file not found: $path" }

    Write-Step ("Step {0}/3: upload {1} ({2})" -f $step.Number, $step.File, $step.Label)
    Write-Info 'Gemini extraction + memory writes: expect about a minute.'

    $expected = $step.Establishes
    $mode = 'fresh start'
    if (-not $freshStart) {
        # The backend never rolls a finding back to an older state, so on a database that
        # already holds newer data the correct result of every step is the final state.
        $expected = $script:FinalState
        $mode = 'database already seeded: asserting the final state'
    }
    Write-Info "Assertion mode: $mode"

    $lastFailure = ''
    $attempts = $MaxRetries + 1
    for ($i = 1; $i -le $attempts; $i++) {
        if ($i -gt 1) { Write-Warn "Retry $($i - 1) of $MaxRetries for $($step.File)" }
        $started = Get-Date
        $resp = $null
        try {
            $resp = Send-Document $path $step.Type
        } catch {
            $lastFailure = "upload error: $($_.Exception.Message)"
            Write-Warn $lastFailure
            continue
        }
        $secs = [int]((Get-Date) - $started).TotalSeconds
        Write-Info ("Upload answered in {0}s: documentId={1} status={2} findingsExtracted={3}" -f $secs, $resp.documentId, $resp.status, $resp.findingsExtracted)

        if ($resp.status -ne 'PROCESSED') {
            $lastFailure = "status is '$($resp.status)', not PROCESSED (the AI extraction step did not complete)"
            Write-Warn $lastFailure
            continue
        }

        $findings = Get-Findings
        Show-Findings $findings

        $problems = @(Test-Findings $findings $expected)
        if ($step.ContainsKey('Evidence')) { $problems = @($problems) + @(Test-Evidence $step.Evidence) }
        if ($problems.Count -gt 0) {
            $lastFailure = 'assertion failed: ' + ($problems -join '; ')
            Write-Warn $lastFailure
            continue
        }

        Write-Ok "Step $($step.Number) established what it must"
        return
    }
    Stop-Demo ("Step {0} ({1}) failed after {2} attempts. Last failure: {3}" -f $step.Number, $step.File, $attempts, $lastFailure)
}

# ---------------------------------------------------------------------------------------
# Final checks
# ---------------------------------------------------------------------------------------
function Test-Recurring {
    Write-Step 'Final check: recurring patterns'
    $r = Get-Json "$BackendUrl/api/patterns/recurring" 60
    $codes = @($r.patterns | ForEach-Object { $_.controlCode } | Sort-Object -Unique)
    foreach ($p in @($r.patterns)) {
        Write-Info ("{0}  years={1}  findings={2}  trend={3}" -f $p.controlCode, ($p.auditYears -join '/'), ($p.findingCodes -join ','), $p.severityTrend)
    }
    $want = @($ExpectedRecurring | Sort-Object)
    if ($codes.Count -ne 3 -or (Compare-Object $codes $want)) {
        Stop-Demo ("Recurring patterns are [{0}], expected exactly [{1}]." -f ($codes -join ', '), ($want -join ', '))
    }
    Write-Ok ('3 recurring controls: ' + ($codes -join ', '))
}

function Test-GoldenQuestion {
    Write-Step 'Final check: the golden question, through the real chat path'
    Write-Info $GoldenQuestion
    $body = (@{ question = $GoldenQuestion } | ConvertTo-Json -Compress)
    $last = ''
    # Hindsight indexes asynchronously; give recall a little time before declaring failure.
    for ($i = 1; $i -le 3; $i++) {
        if ($i -gt 1) { Write-Warn "Retry $($i - 1) of 2 in 20 s"; Start-Sleep -Seconds 20 }
        try {
            $c = Invoke-RestMethod -Uri "$BackendUrl/api/chat" -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 120
        } catch {
            $last = "chat request failed: $($_.Exception.Message)"
            Write-Warn $last
            continue
        }
        $n = @($c.memoriesUsed).Count
        Write-Info ("usedMemory={0}  memories={1}  latency={2} ms" -f $c.usedMemory, $n, $c.latencyMs)
        if ($c.usedMemory -eq $true -and $n -ge 1) {
            Write-Ok "Answered from memory ($n memories cited)"
            return
        }
        $last = "usedMemory=$($c.usedMemory), memories=$n (expected true and at least 1)"
        Write-Warn $last
    }
    Stop-Demo "The golden question did not return a memory-backed answer. Last result: $last"
}

function Show-Bank {
    Write-Step 'Memory bank'
    try {
        $ai = Get-Json "$AiUrl/health" 10
        Write-Host ("   Hindsight bank in use: {0}" -f $ai.bankId) -ForegroundColor White
    } catch {
        Write-Warn "Could not read $AiUrl/health for the bank id: $($_.Exception.Message)"
    }
    Write-Info 'Using dedicated demo bank nexora-demo-v3. Re-uploaded files replace their own memories.'
}

# ---------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------
$sw = [Diagnostics.Stopwatch]::StartNew()
try {
    if ($Clean) { Invoke-Clean }
    Test-Health

    # Final state = the union of every step's expectations (the 2026 audit adds findings
    # but does not restate FIND-001..003, so those keep their 2025 values).
    $script:FinalState = [ordered]@{}
    foreach ($s in $Steps) { foreach ($k in $s.Establishes.Keys) { $script:FinalState[$k] = $s.Establishes[$k] } }

    $existing = @(Get-Findings)
    $freshStart = ($existing.Count -eq 0)
    if ($freshStart) {
        Write-Info 'Findings table is empty: running the strict, step-by-step assertions.'
    } else {
        Write-Warn ("Findings table already holds {0} finding(s) and -Clean was not given. The backend never rolls a finding back, so each step will be checked against the final state. For the full step-by-step proof, re-run with -Clean." -f $existing.Count)
    }

    foreach ($s in $Steps) { Invoke-Seed $s $freshStart }

    Test-Recurring
    Test-GoldenQuestion
    Show-Bank

    $sw.Stop()
    Write-Host ''
    Write-Host ("SEEDED AND VERIFIED in {0:N0} s. Demo data only: fictional company, no real audit data." -f $sw.Elapsed.TotalSeconds) -ForegroundColor Green
    Write-Host 'Before presenting: call /api/readiness?targetYear=2027 once (10-14 s the first time), ask one chat question, reload the dashboard, confirm FIND-001 reads 2025.'
    exit 0
} catch {
    Stop-Demo ("Unexpected error: {0}" -f $_.Exception.Message)
}
