# Retrieves a secret from the CyberArk Central Credential Provider (REST).
$Ccp   = 'https://ccp.example.local'
$Query = [ordered]@{ AppID = 'MyApp'; Safe = 'MySafe'; Object = 'MyAccount' }

[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12   # Windows PowerShell 5.1
$qs = ($Query.GetEnumerator() | ForEach-Object { '{0}={1}' -f $_.Key, [uri]::EscapeDataString($_.Value) }) -join '&'
$account = Invoke-RestMethod -Method Get -Uri "$Ccp/AIMWebService/api/Accounts?$qs"

Write-Host "User: $($account.UserName)"
Write-Host "Secret retrieved ($($account.Content.Length) characters)."
