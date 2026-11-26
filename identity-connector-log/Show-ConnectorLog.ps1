<#
.SYNOPSIS
    Shows a CyberArk Identity Connector log with its UTC timestamps converted to local time.

.DESCRIPTION
    The Identity Connector writes log.txt in UTC, while the Windows event logs and the
    component logs use local time. This script prints the end of the log, or follows it,
    with the leading "yyyy-MM-dd HH:mm:ss" timestamp of each line converted to the time
    zone of this server (daylight saving time included). The log file is only read.

.EXAMPLE
    .\Show-ConnectorLog.ps1 -Tail 200 -Wait
#>
param(
    [string]$Path = 'C:\Program Files\CyberArk\CyberArk Identity Connector\log.txt',
    [int]$Tail = 200,
    [switch]$Wait
)

$zone = [System.TimeZoneInfo]::Local
$read = @{ LiteralPath = $Path; Tail = $Tail }
if ($Wait) { $read.Wait = $true }

Get-Content @read | ForEach-Object {
    if ($_ -match '^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})') {
        $utc = [datetime]::ParseExact($Matches[1], 'yyyy-MM-dd HH:mm:ss', [Globalization.CultureInfo]::InvariantCulture)
        $local = [System.TimeZoneInfo]::ConvertTimeFromUtc([datetime]::SpecifyKind($utc, [DateTimeKind]::Utc), $zone)
        $local.ToString('yyyy-MM-dd HH:mm:ss') + $_.Substring($Matches[1].Length)
    }
    else { $_ }
}
