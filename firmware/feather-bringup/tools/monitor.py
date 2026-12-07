"""Live serial monitor for the Feather bring-up test.

    python -u monitor.py COM8            show everything
    python -u monitor.py COM8 --no-mic   hide the mic lines (handy while testing buttons)
    python -u monitor.py COM6 --dtr      the T-Dongle's log port (needs DTR high to talk)

Press Ctrl+C to stop. If the board is unplugged or re-flashed the monitor waits and reconnects.
Run it with the ESP-IDF Python (it has pyserial): C:\\esp\\tools\\python_env\\idf5.5_py3.12_env\\Scripts\\python.exe
"""
import sys
import time

import serial

args = [a for a in sys.argv[1:] if not a.startswith("--")]
port = args[0] if args else "COM8"
hide_mic = "--no-mic" in sys.argv
with_dtr = "--dtr" in sys.argv   # the T-Dongle's log port only talks while a terminal is "connected" (DTR high)

print("Monitoring %s%s. Ctrl+C to stop." % (port, " (mic lines hidden)" if hide_mic else ""))
pending = ""
try:
    while True:
        try:
            s = serial.Serial()
            s.port = port
            s.baudrate = 115200
            s.timeout = 0.2
            s.dtr = with_dtr       # for the Feather: False, opening the port must not reset the board
            s.rts = False
            s.open()
            print("--- connected ---")
            while True:
                data = s.read(4096)
                if not data:
                    continue
                pending += data.decode("utf-8", "replace").replace("\r", "")
                while "\n" in pending:
                    line, pending = pending.split("\n", 1)
                    if hide_mic and (line.startswith("mic:") or line.startswith("             ")):
                        continue
                    print(line, flush=True)
        except serial.SerialException as e:
            print("--- port lost (%s); waiting for it to come back ---" % e.__class__.__name__, flush=True)
            time.sleep(1)
except KeyboardInterrupt:
    print("\nStopped.")
