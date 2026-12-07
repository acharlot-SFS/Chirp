"""Record a few seconds from the test dongle's microphone and check the 440 Hz tone arrived cleanly.

Needs ffmpeg on PATH and numpy. Usage:  python check-audio.py [device-name-fragment] [seconds]
"""
import re
import subprocess
import sys
import wave

import numpy as np

FRAGMENT = sys.argv[1] if len(sys.argv) > 1 else "Chirp"
OUT = "chirp_mic_test.wav"
SECONDS = int(sys.argv[2]) if len(sys.argv) > 2 else 3


def find_device():
    p = subprocess.run(["ffmpeg", "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
                       capture_output=True, text=True)
    names = re.findall(r'"([^"]+)"\s+\(audio\)', p.stderr)
    print("audio capture devices:", names)
    hits = [n for n in names if FRAGMENT.lower() in n.lower()]
    return hits[0] if hits else None


dev = find_device()
if not dev:
    sys.exit("FAIL: no capture device whose name contains %r" % FRAGMENT)
print("using:", dev)

subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "dshow", "-i", "audio=" + dev,
                "-t", str(SECONDS), OUT], check=True)

with wave.open(OUT) as w:
    rate, ch, width, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
    raw = w.readframes(n)
x = np.frombuffer(raw, dtype="<i2").astype(np.float64)
if ch > 1:
    x = x.reshape(-1, ch)[:, 0]
x /= 32768.0
print("recorded: %.2f s at %d Hz, %d channel(s), %d-bit" % (len(x) / rate, rate, ch, width * 8))

# skip the first 0.3 s (stream start-up), then analyse
y = x[int(0.3 * rate):]
spec = np.abs(np.fft.rfft(y * np.hanning(len(y))))
freqs = np.fft.rfftfreq(len(y), 1.0 / rate)
peak = freqs[np.argmax(spec)]
rms = float(np.sqrt(np.mean(y ** 2)))
# energy in the tone bin versus everything else
band = (freqs > peak - 20) & (freqs < peak + 20)
tone_share = float(np.sum(spec[band] ** 2) / np.sum(spec ** 2))
# dropouts: windows of 5 ms that are nearly silent
win = max(1, int(0.005 * rate))
frames = y[: len(y) // win * win].reshape(-1, win)
quiet = int(np.sum(np.sqrt(np.mean(frames ** 2, axis=1)) < 0.2 * rms))

print("dominant frequency: %.1f Hz (expect 440)" % peak)
print("level: %.1f dBFS rms" % (20 * np.log10(max(rms, 1e-9))))
print("tone share of energy: %.1f %%" % (100 * tone_share))
print("near-silent 5 ms windows (dropouts): %d of %d" % (quiet, len(frames)))
ok = abs(peak - 440) < 5 and tone_share > 0.95 and quiet == 0
print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
