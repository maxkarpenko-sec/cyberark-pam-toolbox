<#
.SYNOPSIS
    Registers the weekly "PSM Chrome Update" scheduled task on a CyberArk PSM server.

.DESCRIPTION
    Run once, as Administrator. It asks for the worker script (PSM-ChromeUpdate-x64.ps1
    or PSM-ChromeUpdate-x86.ps1), the path of WebDriverUpdater.exe and an optional proxy,
    writes the two values into the worker, adds the proxy to WebDriverUpdater.exe.config
    (the task runs as SYSTEM, which has no user proxy settings) and registers the task:
    every Sunday at 03:00, as SYSTEM.
#>
#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$Script = (Read-Host "Path to the worker script (e.g. C:\Scripts\PSM-ChromeUpdate-x64.ps1)").Trim()
$WDU    = (Read-Host "Full path to WebDriverUpdater.exe").Trim()
$Proxy  = (Read-Host "Proxy, e.g. proxy.example.local:8080 (Enter = no proxy)").Trim()
if ($Proxy -and $Proxy -notmatch '^https?://') { $Proxy = "http://$Proxy" }
try {
    (Get-Content $Script) -replace '^\$WDU\s*=.*', "`$WDU   = `"$WDU`"" -replace '^\$Proxy\s*=.*', "`$Proxy = `"$Proxy`"" | Set-Content $Script -Encoding UTF8
    if ($Proxy) {
        $cfg = "$WDU.config"
        if (-not (Test-Path "$cfg.bak")) { Copy-Item $cfg "$cfg.bak" }
        [xml]$x = Get-Content $cfg
        $net = $x.configuration.SelectSingleNode('system.net')
        if (-not $net) { $net = $x.configuration.AppendChild($x.CreateElement('system.net')) }
        $old = $net.SelectSingleNode('defaultProxy'); if ($old) { [void]$net.RemoveChild($old) }
        $dp = $net.AppendChild($x.CreateElement('defaultProxy')); $dp.SetAttribute('useDefaultCredentials', 'true')
        $pr = $dp.AppendChild($x.CreateElement('proxy')); $pr.SetAttribute('usesystemdefault', 'False'); $pr.SetAttribute('proxyaddress', $Proxy); $pr.SetAttribute('bypassonlocal', 'True')
        $x.Save($cfg)
    }
    $A = New-ScheduledTaskAction -Execute "powershell" -Argument "-ExecutionPolicy Unrestricted -File `"$Script`""
    $T = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 3:00
    $P = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    Register-ScheduledTask -TaskName "PSM Chrome Update" -Action $A -Trigger $T -Principal $P -Force | Out-Null
    Write-Host "Task 'PSM Chrome Update' created: Sunday 03:00, proxy: $(if ($Proxy) { $Proxy } else { 'none' })" -ForegroundColor Green
} catch { Write-Host "Error: $_" -ForegroundColor Red }
