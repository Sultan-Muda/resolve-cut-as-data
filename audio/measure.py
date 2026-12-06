# Prints peak, active RMS (windows above -50 dBFS) and length of a 16-bit mono WAV as one JSON line.
#   python3 measure.py <file.wav> [<label>]
# For other formats convert first, e.g.  afconvert -f WAVE -d LEI16@16000 -c 1 in.m4a out.wav
import wave, struct, sys, math, json

if len(sys.argv) < 2:
    sys.exit('usage: measure.py <file.wav> [<label>]')
w = wave.open(sys.argv[1]); n = w.getnframes(); sr = w.getframerate()
if w.getnchannels() != 1 or w.getsampwidth() != 2:
    sys.exit('needs a 16-bit mono WAV')
d = struct.unpack('<%dh' % n, w.readframes(n))
pk = max(1, max((abs(x) for x in d), default=1)); win = max(1, sr * 4 // 10); vals = []
for i in range(0, n - win, win):
    s = d[i:i + win]; r = math.sqrt(sum(x * x for x in s) / win)
    if r > 32768 * 10 ** (-50 / 20):
        vals.append(r)
act = 20 * math.log10(math.sqrt(sum(v * v for v in vals) / len(vals)) / 32768) if vals else -99
print(json.dumps({"k": sys.argv[2] if len(sys.argv) > 2 else sys.argv[1],
                  "peak": round(20 * math.log10(pk / 32768), 1), "act": round(act, 1), "sec": round(n / sr, 2)}))
