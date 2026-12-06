# Prints the length, RMS level, peak and level over time of one or more audio files.
#   python3 envelope.py <step seconds> <file> [<file> ...]
#   python3 envelope.py 0.5 voice.wav
# Files that are not 16-bit WAV are converted with macOS `afconvert` first.
import sys, wave, array, math, os, subprocess, tempfile


def load(p):
    tmp = None
    try:
        w = wave.open(p, 'rb')
        if w.getsampwidth() != 2:
            raise ValueError('not 16-bit')
    except Exception:
        fd, tmp = tempfile.mkstemp(suffix='.wav'); os.close(fd)
        subprocess.run(['afconvert', '-f', 'WAVE', '-d', 'LEI16@48000', '-c', '1', p, tmp], check=True, capture_output=True)
        w = wave.open(tmp, 'rb')
    n = w.getnframes(); ch = w.getnchannels(); sr = w.getframerate()
    a = array.array('h'); a.frombytes(w.readframes(n)); w.close()
    if tmp:
        os.remove(tmp)
    return a, ch, sr, n


def db(x):
    return 20 * math.log10(x / 32768) if x > 0 else -120


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__ or 'usage: envelope.py <step seconds> <file> [<file> ...]')
    step = float(sys.argv[1])
    for p in sys.argv[2:]:
        a, ch, sr, n = load(p)
        w = max(1, int(sr * step) * ch)
        env = []
        for i in range(0, len(a), w):
            s = a[i:i + w]
            env.append(math.sqrt(sum(x * x for x in s) / max(1, len(s))))
        tot = math.sqrt(sum(x * x for x in a) / max(1, len(a)))
        pk = max(abs(x) for x in a) if len(a) else 0
        print("%-62s %5.2fs rms %6.1f pk %6.1f | %s" % (os.path.basename(p)[:62], n / sr, db(tot), db(pk),
                                                       " ".join("%d" % round(db(e)) for e in env)))
