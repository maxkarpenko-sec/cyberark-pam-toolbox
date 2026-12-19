<#
.SYNOPSIS
    Updates Google Chrome (32-bit) and chromedriver on a CyberArk PSM server.

.DESCRIPTION
    Worker script for the "PSM Chrome Update" scheduled task (see Install-Task.ps1).
    It stops the PSM service, updates Chrome from the enterprise MSI, lets CyberArk's
    WebDriverUpdater fetch the matching chromedriver, checks that both versions match,
    re-applies the PSM AppLocker rules and starts the PSM service again.

    The PSM service is stopped first, so active sessions on this server are closed.
    A log is written next to the script: <date>_SUCCESS.txt or <date>_FAILED.txt.

    $WDU and $Proxy below are filled in by Install-Task.ps1.
#>
$WDU   = "C:\WebDriverUpdater\WebDriverUpdater.exe"
$Proxy = ""
$PSM   = "C:\Program Files (x86)\CyberArk\PSM"
$Comp  = "$PSM\Components"
$App   = "C:\Program Files (x86)\Google\Chrome\Application"
$Url   = "https://dl.google.com/chrome/install/GoogleChromeStandaloneEnterprise.msi"
$Msi   = "$env:TEMP\chrome.msi"
$Log   = "$PSScriptRoot\$(Get-Date -Format 'yyyy-MM-dd_HH-mm')_RUNNING.txt"
[Net.ServicePointManager]::SecurityProtocol = 'Tls12'
$ProgressPreference = 'SilentlyContinue'
$ErrorActionPreference = 'Stop'
$Status = "SUCCESS"
$Px = @{}; if ($Proxy) { $Px = @{ Proxy = $Proxy; ProxyUseDefaultCredentials = $true } }
function Log($m) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $m" | Add-Content $Log }

try {
    Log "Step 1: Stopping PSM service"
    Get-Service -DisplayName "*Privileged Session Manager*" | Stop-Service -Force
    Log "PSM service stopped"

    Log "Step 2: Waiting 90 seconds"
    Start-Sleep -Seconds 90

    Log "Step 3: Killing chrome and chromedriver processes"
    Get-Process chrome, chromedriver -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Log "Chrome version before: $((Get-Item "$App\chrome.exe").VersionInfo.FileVersion)"

    Log "Step 4: Downloading $Url $(if ($Proxy) { "via proxy $Proxy" } else { 'direct' })"
    Invoke-WebRequest $Url -OutFile $Msi -UseBasicParsing -TimeoutSec 600 @Px
    $sig = (Get-AuthenticodeSignature $Msi).Status
    Log "Downloaded: $((Get-Item $Msi).Length) bytes, signature: $sig"
    if ($sig -ne 'Valid') { throw "MSI signature is not valid: $sig" }

    Log "Step 5: Installing Chrome MSI"
    $p = Start-Process msiexec.exe -ArgumentList "/i `"$Msi`" /qn /norestart" -Wait -PassThru
    Log "msiexec exit code: $($p.ExitCode)"
    if ($p.ExitCode -notin 0, 1638, 3010) { throw "msiexec failed, exit code $($p.ExitCode)" }
    if (Test-Path "$App\new_chrome.exe") {
        Log "new_chrome.exe found, running setup.exe --rename-chrome-exe"
        Get-Process chrome -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        $Setup = Get-ChildItem "$App\*\Installer\setup.exe" | Sort-Object { [version]$_.Directory.Parent.Name } | Select-Object -Last 1
        $p = Start-Process $Setup.FullName -ArgumentList "--rename-chrome-exe --system-level" -Wait -PassThru
        Log "setup.exe exit code: $($p.ExitCode)"
    }
    $cv = (Get-Item "$App\chrome.exe").VersionInfo.FileVersion
    Log "Chrome version after: $cv"

    Log "Step 6: Running WebDriverUpdater (run 1)"
    $p = Start-Process $WDU -WorkingDirectory (Split-Path $WDU) -Wait -PassThru
    Log "WebDriverUpdater run 1 exit code: $($p.ExitCode)"
    Log "Step 6: Running WebDriverUpdater (run 2)"
    $p = Start-Process $WDU -WorkingDirectory (Split-Path $WDU) -Wait -PassThru
    Log "WebDriverUpdater run 2 exit code: $($p.ExitCode)"

    Log "Step 7: Copying $Comp\x64\chromedriver.exe to $Comp\chromedriver.exe"
    Copy-Item "$Comp\x64\chromedriver.exe" "$Comp\chromedriver.exe" -Force
    $dv = (Get-Item "$Comp\chromedriver.exe").VersionInfo.FileVersion
    Log "chromedriver version: $dv"
    if ($cv.Substring(0, $cv.LastIndexOf('.')) -ne $dv.Substring(0, $dv.LastIndexOf('.'))) { throw "Version mismatch: Chrome $cv, chromedriver $dv" }
    Log "Versions match"

    Log "Step 8: Running PSMConfigureAppLocker.ps1"
    Set-Location "$PSM\Hardening"
    $ErrorActionPreference = 'Continue'
    & .\PSMConfigureAppLocker.ps1 *>&1 | ForEach-Object { Log "    $_" }
    $ErrorActionPreference = 'Stop'
    Log "PSMConfigureAppLocker.ps1 finished"
}
catch {
    $Status = "FAILED"
    Log "ERROR: $($_.Exception.Message)"
}
finally {
    $ErrorActionPreference = 'Stop'
    try {
        Log "Step 9: Starting PSM service"
        Get-Service -DisplayName "*Privileged Session Manager*" | Start-Service
        Log "PSM service status: $((Get-Service -DisplayName "*Privileged Session Manager*").Status)"
    } catch { $Status = "FAILED"; Log "ERROR: $($_.Exception.Message)" }
    try {
        Log "Step 10: Waiting 60 seconds, then disabling Google Updater"
        Start-Sleep -Seconds 60
        Get-Service GoogleUpdater* | ForEach-Object { Set-Service $_.Name -StartupType Disabled; Stop-Service $_.Name -Force }
        Get-ScheduledTask -TaskName GoogleUpdaterTask* -ErrorAction SilentlyContinue | Disable-ScheduledTask | Out-Null
        Log "Services: $((Get-Service GoogleUpdater* | ForEach-Object { "$($_.Name) $($_.Status) $($_.StartType)" }) -join '; ')"
        Log "Tasks: $((Get-ScheduledTask -TaskName GoogleUpdaterTask* -ErrorAction SilentlyContinue | ForEach-Object { "$($_.TaskName) $($_.State)" }) -join '; ')"
    } catch { $Status = "FAILED"; Log "ERROR: $($_.Exception.Message)" }
    Log "RESULT: $Status"
    Rename-Item $Log -NewName ((Split-Path $Log -Leaf) -replace 'RUNNING', $Status)
}
