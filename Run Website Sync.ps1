param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$OutputEncoding = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = $OutputEncoding
$runtime = Join-Path $PSScriptRoot '.runtime\website-sync'
New-Item -ItemType Directory -Force -Path $runtime | Out-Null
$log = Join-Path $runtime 'sync.log'
$statusPath = Join-Path $runtime 'latest.json'
$lease = New-Object System.Threading.Mutex($false, 'Local\ResidualInertiaWebsiteSync')
try { $acquired = $lease.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $acquired = $true }
if (-not $acquired) { $lease.Dispose(); exit 75 }
function Write-SyncLog([string]$Message) {
    Add-Content -LiteralPath $log -Value ('[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message) -Encoding UTF8
}
function Invoke-SyncProcess([string]$Executable, [string]$Arguments) {
    # Capture native stderr as text: Git writes successful fetch/push progress there.
    # PowerShell 5 otherwise mistakes that output for a terminating error.
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = $Executable
    $info.Arguments = $Arguments
    $info.WorkingDirectory = $PSScriptRoot
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $info.StandardOutputEncoding = New-Object System.Text.UTF8Encoding($false)
    $info.StandardErrorEncoding = New-Object System.Text.UTF8Encoding($false)
    $child = New-Object System.Diagnostics.Process
    $child.StartInfo = $info
    try {
        [void]$child.Start()
        $stdout = $child.StandardOutput.ReadToEndAsync()
        $stderr = $child.StandardError.ReadToEndAsync()
        if (-not $child.WaitForExit(540000)) {
            $child.Kill()
            throw 'Website sync subprocess timed out.'
        }
        foreach ($line in @($stdout.Result, $stderr.Result) -split "`r?`n" | Where-Object { $_ }) { Write-SyncLog $line }
        if ($child.ExitCode -ne 0) { throw ('Website sync subprocess failed (exit {0}); see sync.log.' -f $child.ExitCode) }
    } finally {
        $child.Dispose()
    }
}
$started = (Get-Date).ToUniversalTime().ToString('o')
try {
    $paths = Get-Content -LiteralPath (Join-Path $runtime 'paths.json') -Raw | ConvertFrom-Json
    $env:PATH = (@($paths.node, $paths.python, $paths.git) | ForEach-Object { Split-Path -Parent $_ }) -join ';'
    $env:PATH += ';' + [Environment]::GetEnvironmentVariable('PATH', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('PATH', 'User')
    $env:PYTHONDONTWRITEBYTECODE = '1'
    $env:TEMP = Join-Path $runtime 'temp'
    $env:TMP = $env:TEMP
    New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
    $portal = & $paths.node (Join-Path $PSScriptRoot 'scripts\resolve_portal.mjs') $PSScriptRoot
    if ($LASTEXITCODE -ne 0) { throw 'Could not locate the market portal.' }
    Write-SyncLog 'Reading the completed dashboard export and publishing validated market data.'
    # Read source outputs only. Do not update the dashboard, portal, or daily archive.
    $shell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $publishArgument = if ($CheckOnly) { '' } else { '-Publish' }
    $publicationResultPath = Join-Path $runtime 'publication-result.json'
    Invoke-SyncProcess $shell ('-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{0}" -PortalPath "{1}" -ResultPath "{2}" {3}' -f (Join-Path $PSScriptRoot 'Update Website.ps1'), $portal, $publicationResultPath, $publishArgument)
    if ($CheckOnly) {
        $market = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'content\market\latest.json') -Raw | ConvertFrom-Json
        $reading = @{ dataAsOf = $market.market.regimeDate; score = $market.market.regimeScore; commit = $null }
    } else {
        $reading = Get-Content -LiteralPath $publicationResultPath -Raw | ConvertFrom-Json
        if ($reading.status -ne 'pushed' -or [datetime]$reading.finishedAt -lt [datetime]$started) { throw 'Missing or stale publication result.' }
    }
    $result = [ordered]@{ status = $(if ($CheckOnly) { 'validated' } else { 'pushed' }); startedAt = $started; finishedAt = (Get-Date).ToUniversalTime().ToString('o'); dataAsOf = $reading.dataAsOf; score = $reading.score; publishedCommit = $reading.commit; message = 'Public content validated; GitHub Actions deploys changed commits to Cloudflare.' }
    $result | ConvertTo-Json | Set-Content -LiteralPath $statusPath -Encoding UTF8
    Write-SyncLog 'Sync completed. Historical archives and author reports are preserved.'
} catch {
    Write-SyncLog ('FAILED: ' + $_.Exception.Message)
    [ordered]@{ status = 'error'; startedAt = $started; finishedAt = (Get-Date).ToUniversalTime().ToString('o'); message = $_.Exception.Message } | ConvertTo-Json | Set-Content -LiteralPath $statusPath -Encoding UTF8
    exit 1
} finally {
    $lease.ReleaseMutex()
    $lease.Dispose()
}
