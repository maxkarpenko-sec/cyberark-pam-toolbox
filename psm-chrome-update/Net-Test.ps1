<#
.SYNOPSIS
    Shows whether this account can reach the Chrome download server, and through which proxy.

.DESCRIPTION
    The update task runs as SYSTEM, and SYSTEM often has no proxy although the logged-on
    administrator does. Run this script once interactively and once from a scheduled task
    as SYSTEM, then compare the two blocks it appends to NetTest.txt next to the script.
#>
$f = "$PSScriptRoot\NetTest.txt"
$u = "https://dl.google.com/chrome/install/GoogleChromeStandaloneEnterprise64.msi"
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'
function W($m) { $m | Add-Content $f }

W "===== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  Account: $(whoami)"
W "Logged-on users:"; W (quser 2>&1 | Out-String)
W "Proxy used by Invoke-WebRequest: $([System.Net.WebRequest]::DefaultWebProxy.GetProxy($u))"
W "WinHTTP proxy:"; W (netsh winhttp show proxy | Out-String)
$t = Test-NetConnection dl.google.com -Port 443 -WarningAction SilentlyContinue
W "TCP dl.google.com:443 : $($t.TcpTestSucceeded) ($($t.RemoteAddress))"
try { $r = Invoke-WebRequest $u -Method Head -UseBasicParsing; W "HEAD request: OK, status $($r.StatusCode)" }
catch { W "HEAD request: ERROR $($_.Exception.Message)" }
