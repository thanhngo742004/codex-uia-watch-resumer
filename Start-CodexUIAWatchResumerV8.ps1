param(
    [Parameter(Mandatory=$true)]
    [string]$Target,

    [switch]$Smart,
    [switch]$Inspect,
    [switch]$Watch,
    [switch]$WatchOnly,
    [switch]$Now,
    [string]$At = "",
    [double]$AfterMinutes = 0,
    [double]$AfterHours = 0,
    [int]$LastLines = 12,
    [int]$BufferMinutes = 2,
    [int]$MaxRetries = 3,
    [double]$RetryMinutes = 15,
    [double]$ReadBackSeconds = 20,
    [switch]$NoReadBack,
    [string]$Command = "/goal resume",
    [double]$ScanMinutes = 120,
    [double]$FirstScanMinutes = -1,
    [double]$WindowRetryMinutes = 5,
    [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not $SkipInstall) {
    Write-Host "Installing/checking Python dependencies..."
    python -m pip install --user pyautogui pygetwindow pyperclip uiautomation
}

$argsList = @(
    "$ScriptDir\codex_uia_watch_resumer_v8.py",
    "--target", $Target,
    "--last-lines", "$LastLines",
    "--buffer-minutes", "$BufferMinutes",
    "--max-retries", "$MaxRetries",
    "--retry-minutes", "$RetryMinutes",
    "--read-back-seconds", "$ReadBackSeconds",
    "--command", $Command,
    "--scan-minutes", "$ScanMinutes",
    "--window-retry-minutes", "$WindowRetryMinutes"
)

if ($Smart) { $argsList += "--smart" }
if ($Inspect) { $argsList += "--inspect" }
if ($Watch) { $argsList += "--watch" }
if ($WatchOnly) { $argsList += "--watch-only" }
if ($Now) { $argsList += "--now" }
if ($At -ne "") { $argsList += @("--at", $At) }
if ($AfterMinutes -ne 0) { $argsList += @("--after-minutes", "$AfterMinutes") }
if ($AfterHours -ne 0) { $argsList += @("--after-hours", "$AfterHours") }
if ($NoReadBack) { $argsList += "--no-read-back" }
if ($FirstScanMinutes -ge 0) { $argsList += @("--first-scan-minutes", "$FirstScanMinutes") }

Write-Host "Starting Codex UIA Watch Resumer v8..."
python @argsList
