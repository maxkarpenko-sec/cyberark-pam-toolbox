# Retrieves a secret from the local CyberArk Credential Provider (CLIPasswordSDK.exe).
$Sdk    = 'C:\Program Files (x86)\CyberArk\ApplicationPasswordProvider\Utils\CLIPasswordSDK.exe'
$AppId  = 'MyApp'
$Safe   = 'MySafe'
$Object = 'MyAccount'

$secret = & $Sdk GetPassword /p "AppDescs.AppID=$AppId" /p "Query=Safe=$Safe;Folder=Root;Object=$Object" /o Password
if ($LASTEXITCODE -ne 0) { throw "CLIPasswordSDK failed: $secret" }

Write-Host "Secret retrieved ($($secret.Length) characters)."
# Use $secret where the script used a hard-coded password.
