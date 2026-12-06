# Finds sound onsets (footsteps, hits, drum strikes) in an audio file and prints their times in seconds.
#   python3 onsets.py <file> [<from seconds> [<threshold dBFS>]]
#   python3 onsets.py steps.wav 0 -34
# Use the times to cut on the beat or to place markers (timeline.AddMarker) from a script.
# Converts with macOS `afconvert` to 48 kHz mono first. Window 10 ms; an onset is a local peak above the
# threshold that rises at least 10 dB over the previous 60 ms, at least 0.2 s after the last one.
import sys, wave, array, math, subprocess, tempfile, os


def load(p):
    fd, tmp = tempfile.mkstemp(suffix='.wav'); os.close(fd)
    try:
        subprocess.run(['afconvert', '-f', 'WAVE', '-d', 'LEI16@48000', '-c', '1', p, tmp], check=True, capture_output=True)
        w = wave.open(tmp); a = array.array('h'); a.frombytes(w.readframes(w.getnframes())); w.close()
    finally:
        os.remove(tmp)
    return a


def onsets(p, t0=0.0, thr_db=-34.0, gap=0.2):
    a = load(p); sr = 48000; h = 480
    env = [math.sqrt(sum(x * x for x in a[i:i + h]) / h) for i in range(0, len(a) - h, h)]
    db = [20 * math.log10(max(e, 1) / 32768) for e in env]
    out = []; last = -9.0
    for k in range(2, len(db) - 1):
        t = k * h / sr
        if t < t0:
            continue
        if (db[k] > thr_db and db[k] - min(db[max(0, k - 6):k]) > 10
                and db[k] >= db[k - 1] and db[k] >= db[k + 1] and t - last > gap):
            out.append(round(t, 2)); last = t
    return out


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit('usage: onsets.py <file> [<from seconds> [<threshold dBFS>]]')
    t0 = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    thr = float(sys.argv[3]) if len(sys.argv) > 3 else -34.0
    print(onsets(sys.argv[1], t0, thr))
