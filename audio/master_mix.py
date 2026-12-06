# Masters a 16-bit stereo WAV: +GAIN dB, linked peak limiter at CEIL dBFS (5 ms look-ahead, 150 ms release).
#   python3 master_mix.py <in.wav> <out.wav> <gain dB> <ceiling dBFS>       e.g. ... 2 -1
# Input: 16-bit stereo WAV. Pure Python, no dependencies; slow on long files. A peak limiter, not a loudness normaliser.
import wave, struct, sys, math
from collections import deque
src, dst, GAIN, CEIL = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
w = wave.open(src); sr = w.getframerate(); n = w.getnframes(); assert w.getnchannels() == 2
d = struct.unpack('<%dh' % (2 * n), w.readframes(n))
g = 10 ** (GAIN / 20); c = 10 ** (CEIL / 20)
L = [v * g / 32768.0 for v in d[0::2]]; R = [v * g / 32768.0 for v in d[1::2]]
need = [min(1.0, c / max(abs(a), abs(b), 1e-9)) for a, b in zip(L, R)]
la = int(sr * 0.005); rel = math.exp(-1.0 / (sr * 0.15))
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
    t = wmin[i]; env = t if t < env else t + (env - t) * rel
    a = max(-c, min(c, L[i] * env)); b = max(-c, min(c, R[i] * env))
    out += struct.pack('<hh', int(a * 32767), int(b * 32767))
o = wave.open(dst, 'wb'); o.setnchannels(2); o.setsampwidth(2); o.setframerate(sr); o.writeframes(bytes(out)); o.close()
print('ok', round(n / sr, 2), 's')
