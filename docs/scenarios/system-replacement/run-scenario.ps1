<#
  Runs the "verified in March, system replaced in June" scenario and saves the results.
  Fictional demo data only. See README.md in this folder for how to start the services.

  Safety: it refuses to run unless the AI service is on a bank named nexora-scenario*,
  and unless the backend and that bank are both empty. Memories cannot be deleted, so it must
  never touch nexora-demo-v3.
#>
param(
    [string]$BackendUrl = 'http://localhost:8081',
    [string]$AiUrl      = 'http://localhost:8001'
)
$ErrorActionPreference = 'Stop'
$Question = 'What is the status of backup restoration testing for BR-04, and does anything still need testing?'
$OutFile  = Join-Path $PSScriptRoot 'results-latest.txt'
$Lines    = New-Object System.Collections.ArrayList

function Say($text) { Write-Host $text; [void]$Lines.Add([string]$text) }
function Get-Api($path) { Invoke-RestMethod -Uri ($BackendUrl + $path) -TimeoutSec 180 }

# --- Safety checks -------------------------------------------------------------------
$ai = Invoke-RestMethod -Uri "$AiUrl/health" -TimeoutSec 15
if ($ai.bankId -notlike 'nexora-scenario*') { throw "AI service is on bank '$($ai.bankId)'. Start it on a nexora-scenario* bank." }
foreach ($s in 'extraction', 'memory', 'answer') {
    if ($ai.config.stubs.$s -ne $false) { throw "Stub '$s' is on. All three must be false." }
}
$health = Get-Api '/api/health'
if ($health.aiService -ne 'UP' -or $health.hindsight -ne 'UP') { throw 'The backend cannot reach the AI service or Hindsight.' }
if ((Get-Api '/api/findings' | ConvertTo-Json -Depth 6 -Compress) -match 'FIND-') { throw 'The backend already has findings. Use a new H2_FILE.' }
if ((Get-Api '/api/memory/recent' | ConvertTo-Json -Depth 8 -Compress) -match 'FIND-|control:') {
    throw 'The bank behind the backend already has memories. Use a new nexora-scenario-* bank, and check AI_SERVICE_URL.'
}

# --- Steps ---------------------------------------------------------------------------
function Send-Report($file) {
    $path = Join-Path $PSScriptRoot $file
    $raw = & curl.exe --silent --show-error --max-time 240 -F "file=@$path;type=application/pdf" "$BackendUrl/api/documents/upload"
    $r = ($raw | Out-String) | ConvertFrom-Json
    if ($r.status -ne 'PROCESSED') { throw "Upload of $file did not complete: $raw" }
    Say "Uploaded $file (findings extracted: $($r.findingsExtracted))"
    Start-Sleep -Seconds 20   # Hindsight indexes in the background
}
function Show-State($label) {
    Say ''; Say "=== $label ==="
    $body = @{ question = $Question } | ConvertTo-Json -Compress
    $a = Invoke-RestMethod -Uri "$BackendUrl/api/chat" -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 180
    Say "Q: $Question"
    Say "A: $($a.answer)"
    Say "Memories cited: $(@($a.memoriesUsed).Count)"
    Say 'Findings:'
    foreach ($f in (Get-Api '/api/findings')) { Say "  $($f.code) $($f.controlCode) $($f.severity) $($f.status) $($f.auditYear)" }
    Say 'Remediation risk:'
    $risk = @((Get-Api '/api/risk/remediation').atRisk)
    if ($risk.Count -eq 0) { Say '  (none listed)' }
    foreach ($r in $risk) { Say "  $($r.findingCode) $($r.controlCode) $($r.riskLevel) $($r.evidenceStatus)" }
}

Say "Scenario run $(Get-Date -Format 'yyyy-MM-dd HH:mm')  bank=$($ai.bankId)"
Send-Report 'scenario-2026-03-verification.pdf'
Show-State 'After the March report'
Say ''
Send-Report 'scenario-2026-06-system-change.pdf'
Show-State 'After the June report'
Say 'Readiness for 2027:'
foreach ($c in (Get-Api '/api/readiness?targetYear=2027').controls) { Say "  $($c.controlCode) $($c.riskLevel) - $($c.evidenceGap)" }

$Lines | Set-Content -Path $OutFile -Encoding UTF8
Write-Host "`nSaved to $OutFile" -ForegroundColor Green
