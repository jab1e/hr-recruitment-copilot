[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$TaskName = "HRCopilotDailyBackup",
    [string]$Time = "02:00",
    [int]$KeepLast = 30,
    [string]$OutputDir = "",
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"
$BackupScript = Join-Path $RootDir "scripts\backup_db.py"

if (-not $OutputDir) {
    $OutputDir = Join-Path $RootDir "backups"
}

if ($Uninstall) {
    if ($PSCmdlet.ShouldProcess($TaskName, "Menghapus scheduled task")) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
        Write-Host "Task '$TaskName' dihapus." -ForegroundColor Yellow
    }
    exit 0
}

if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtualenv tidak ditemukan di $VenvPython."
    exit 1
}

if (-not (Test-Path $BackupScript)) {
    Write-Error "Skrip backup tidak ditemukan di $BackupScript."
    exit 1
}

$Arguments = "`"$BackupScript`" --output-dir `"$OutputDir`" --keep-last $KeepLast"

if ($PSCmdlet.ShouldProcess($TaskName, "Mendaftarkan backup harian pukul $Time ($VenvPython $Arguments)")) {
    $Action = New-ScheduledTaskAction -Execute $VenvPython -Argument $Arguments -WorkingDirectory $RootDir
    $Trigger = New-ScheduledTaskTrigger -Daily -At $Time
    $Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
    Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
    Write-Host "Task '$TaskName' terdaftar: setiap hari pukul $Time, simpan $KeepLast arsip terbaru di $OutputDir." -ForegroundColor Green
}
