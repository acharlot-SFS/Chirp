# Puts the test firmware back into the ROM bootloader (so it can be re-flashed without the BOOT button).
# Opens the "Chirp Log" serial port at 1200 baud and closes it again, which the firmware treats as the signal.
param([Parameter(Mandatory = $true)][string]$Port)

$p = New-Object System.IO.Ports.SerialPort $Port, 1200, "None", 8, "one"
$p.DtrEnable = $true
$p.Open()
Start-Sleep -Milliseconds 300
$p.DtrEnable = $false
Start-Sleep -Milliseconds 150
$p.Close()
Write-Output "Sent the 1200 baud touch on $Port. The dongle should now show up as an Espressif USB-Serial/JTAG device."
