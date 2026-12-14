# Run an isolated, free public-data pass every 24 hours after the initial live import.
# A short-lived Python process releases both embedding models between passes.
param([ValidateRange(1,100)][int]$Limit = 3, [switch]$WaitFirst)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$python = (Resolve-Path -LiteralPath 'venv/Scripts/python.exe').Path
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:OMP_NUM_THREADS = '2'
$env:PYTHONUNBUFFERED = '1'
$log = Join-Path (Get-Location) 'public-courts.log'
$lock = [System.IO.File]::Open((Join-Path (Get-Location) 'public-courts.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
try {
    if ($WaitFirst) { Start-Sleep -Seconds 86400 }
    while ($true) {
        if (([System.IO.DriveInfo]::new([System.IO.Path]::GetPathRoot($python))).AvailableFreeSpace -lt 4GB) {
            Add-Content -LiteralPath $log -Value "Stopped at disk reserve $(Get-Date -Format o)"
            break
        }
        Add-Content -LiteralPath $log -Value "Public pass $(Get-Date -Format o)"
        $job = Start-Process -FilePath $python -ArgumentList @('-X','utf8','-m','scripts.import_open_courts','--rotate','--limit',$Limit) -WorkingDirectory (Get-Location).Path -PassThru -Wait -WindowStyle Hidden -RedirectStandardOutput 'public-courts-last.log' -RedirectStandardError 'public-courts-errors.log'
        Get-Content -LiteralPath 'public-courts-last.log' | Add-Content -LiteralPath $log
        Add-Content -LiteralPath $log -Value "Exit $($job.ExitCode) $(Get-Date -Format o)"
        Start-Sleep -Seconds 86400
    }
} finally {
    $lock.Dispose()
}
