# Raises a mono voice WAV by GAIN dB and limits peaks to CEIL dBFS (5 ms look-ahead, 120 ms release).
#   python3 level_voice.py <in.wav> <out.wav> <gain dB> <ceiling dBFS>      e.g. ... 6 -1
# Input: 16-bit mono WAV. Pure Python, no dependencies; slow on long files.
import wave, struct, sys, math
from collections import deque
src, dst, GAIN, CEIL = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
w = wave.open(src); sr = w.getframerate(); n = w.getnframes()
x = [v / 32768.0 for v in struct.unpack('<%dh' % n, w.readframes(n))]
g = 10 ** (GAIN / 20); c = 10 ** (CEIL / 20)
y = [v * g for v in x]
la = int(sr * 0.005); rel = math.exp(-1.0 / (sr * 0.12))
# required gain per sample = min(1, c/|y|) over the look-ahead window
need = [min(1.0, c / abs(v)) if v != 0 else 1.0 for v in y]
dq = deque(); wmin = [1.0] * n
for i in range(n + la):
    if i < n:
        while dq and need[dq[-1]] >= need[i]: dq.pop()
        dq.append(i)
    j = i - la
    if j >= 0:
        while dq and dq[0] < j - la: dq.popleft()
        wmin[j] = need[dq[0]]
env = 1.0; out = bytearray()
for i in range(n):
    t = wmin[i]
    env = t if t < env else t + (env - t) * rel
    v = max(-c, min(c, y[i] * env))
    out += struct.pack('<h', int(v * 32767))
o = wave.open(dst, 'wb'); o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr); o.writeframes(bytes(out)); o.close()
print('ok', n / sr, 's')
