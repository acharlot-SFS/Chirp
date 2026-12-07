# Asks the test dongle (over its serial log port) to tap keys, and checks that Windows sees them.
# Taps Right-Shift + F13 ('k') and Right-Shift alone ('m'). Both are harmless keys.
param([Parameter(Mandatory = $true)][string]$Port)

Add-Type -TypeDefinition @"
using System.Runtime.InteropServices;
public static class KeyState {
    [DllImport("user32.dll")] public static extern short GetAsyncKeyState(int vKey);
}
"@

$VK_F13 = 0x7C
$VK_RSHIFT = 0xA1

function Test-Tap([string]$command, [string]$label) {
    $p = New-Object System.IO.Ports.SerialPort $Port, 115200, "None", 8, "one"
    $p.DtrEnable = $true
    $p.Open()
    Start-Sleep -Milliseconds 300
    $p.Write($command)
    $f13Seen = $false; $shiftSeen = $false
    $end = (Get-Date).AddMilliseconds(900)
    while ((Get-Date) -lt $end) {
        if ([KeyState]::GetAsyncKeyState($VK_F13) -band 0x8000) { $f13Seen = $true }
        if ([KeyState]::GetAsyncKeyState($VK_RSHIFT) -band 0x8000) { $shiftSeen = $true }
        Start-Sleep -Milliseconds 5
    }
    Start-Sleep -Milliseconds 300
    $reply = $p.ReadExisting()
    $p.Close()
    $released = -not (([KeyState]::GetAsyncKeyState($VK_F13) -band 0x8000) -or ([KeyState]::GetAsyncKeyState($VK_RSHIFT) -band 0x8000))
    "{0}: F13 seen={1}  Right-Shift seen={2}  released afterwards={3}" -f $label, $f13Seen, $shiftSeen, $released
    if ($reply) { "   dongle said: " + ($reply.Trim() -replace "\s+", " | ") }
}

Test-Tap "k" "Right-Shift + F13 tap"
Test-Tap "m" "Right-Shift alone  "
