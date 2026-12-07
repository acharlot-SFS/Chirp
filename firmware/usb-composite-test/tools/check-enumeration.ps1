# Lists what Windows made of the test dongle (VID 303A, PID 8000): the composite device, its
# functions, the serial port, any keyboard, and the microphone endpoint.
$vp = "VID_303A&PID_8000"

Write-Output "=== devices with $vp ==="
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like "*$vp*" } |
    Sort-Object InstanceId |
    ForEach-Object { "{0,-42} | {1,-12} | {2,-7} | {3}" -f $_.FriendlyName, $_.Class, $_.Status, $_.InstanceId }

Write-Output ""
Write-Output "=== audio input endpoints ==="
Get-PnpDevice -Class AudioEndpoint -PresentOnly | ForEach-Object { "{0} | {1}" -f $_.FriendlyName, $_.Status }

Write-Output ""
Write-Output "=== serial ports ==="
Get-CimInstance Win32_PnPEntity | Where-Object { $_.PNPClass -eq "Ports" } | ForEach-Object { "{0} | {1}" -f $_.Name, $_.PNPDeviceID }
