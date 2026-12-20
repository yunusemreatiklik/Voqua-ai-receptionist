$ErrorActionPreference = 'Stop'
$Base = 'http://127.0.0.1:8000'
$Health = Invoke-RestMethod "$Base/health"
if ($Health.calendar_mode -ne 'local') { throw 'This automatic demo only runs in local mode.' }
$Call = [guid]::NewGuid().ToString()
$Date = [DateTime]::UtcNow.AddDays((Get-Random -Minimum 2 -Maximum 60)).ToString('yyyy-MM-dd')
$Time = "${Date}T10:00:00Z"
function Send-Turn([string]$Text) {
    $Body = @{call_id=$Call;event_id=[guid]::NewGuid().ToString();caller_number='+12025550101';transcript=$Text} | ConvertTo-Json
    Invoke-RestMethod -Method Post -Uri "$Base/webhooks/inbound-call" -ContentType 'application/json' -Body $Body
}
Send-Turn 'I need a consultation' | ConvertTo-Json
$Confirmation = Send-Turn "My name is Alex, $Time"
$Confirmation | ConvertTo-Json
if ($Confirmation.status -eq 'awaiting_confirmation') { Send-Turn 'yes' | ConvertTo-Json }
Invoke-RestMethod "$Base/demo/bookings" | ConvertTo-Json
