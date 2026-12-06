"""
cutlist.py - write an edit as data, then let a script lay it on a DaVinci Resolve timeline.

You describe the picture as a sequence of shots (clip name, in and out frame, an optional dissolve),
and the sound and overlays relative to those shots. Running your plan writes a JSON cut list that
`resolve/build_timeline.py` reads, prints where every shot starts, and lists any clash: two items on
the same track that overlap, which Resolve would silently head-trim.

    from cutlist import Cut
    cut = Cut('My film v01', fps=24, width=1080, height=1920)
    cut.shot('S01', 'SH01_v02', 0, 120)                   # frames 0-119 of clip SH01_v02
    cut.shot('S02', 'SH02_v01', 12, 108, dissolve=12)     # 12-frame dissolve from S01
    cut.still('S03', 'Map_v01', 96, dynamic_zoom=True)    # a picture held for 4 s
    cut.clip_sound('S02', track=1, gain=-3)               # the shot's own sound, in sync
    cut.audio(2, 'Rain bed', cut.start('S01'), 0, 240, gain=-12, fade_in=12)
    cut.overlay(3, 'Title_v01', cut.start('S01') + 12, 72, fade_in=6, fade_out=6)
    cut.write('my_film_v01.json')

Frames are timeline frames from the start of the timeline (0 = the timeline's first frame).
Clip names are media-pool names, matched without their file extension.
"""
import json
import sys

STILL_PIECE = 120   # Resolve gives a still at most 120 frames per append; the builder splits longer holds


class Cut:
    def __init__(self, timeline, fps=24, width=None, height=None, strip=None, prefer_bins=None):
        self.timeline = timeline
        self.fps = fps
        self.width = width
        self.height = height
        self.strip = list(strip or [])              # substrings removed from media-pool names before matching
        self.prefer_bins = list(prefer_bins or [])  # if two clips share a name, take the one in these bins
        self.video = []
        self.audio_rows = []
        self._shots = {}
        self._end = 0
        self._last_track = 1

    # ---- picture ----------------------------------------------------------------------------
    def shot(self, id, clip, i, o, dissolve=0, fade_in=0, dynamic_zoom=False, props=None, src_frames=None):
        """A moving shot: source frames i (inclusive) to o (exclusive).
        dissolve: frames of overlap with the previous shot. The incoming shot goes on the other of V1/V2
        and fades in over the outgoing one (or, if it lands underneath, the outgoing one fades out).
        src_frames: play this many source frames over the (o - i) timeline frames (a constant retime)."""
        if o is None or o <= i:
            raise ValueError('%s: out frame must be after in frame' % id)
        return self._add(id, clip, i, o - i, False, dissolve, fade_in, dynamic_zoom, props, src_frames)

    def still(self, id, clip, frames, dissolve=0, fade_in=0, dynamic_zoom=False, props=None):
        """A still image held for `frames` timeline frames."""
        if frames <= 0:
            raise ValueError('%s: a still needs a length' % id)
        return self._add(id, clip, 0, frames, True, dissolve, fade_in, dynamic_zoom, props, None)

    def _add(self, id, clip, i, n, still, dissolve, fade_in, dz, props, src_frames):
        if id in self._shots:
            raise ValueError('shot id %s used twice' % id)
        rec = self._end - dissolve
        if rec < 0:
            raise ValueError('%s: dissolve longer than the cut so far' % id)
        if dissolve:
            prev = self.video[-1] if self.video else None
            track = 2 if self._last_track == 1 else 1
            if track == 1 and prev is not None:
                # incoming shot sits under the outgoing one: fade the outgoing shot out instead
                prev['fade_out'] = max(prev['fade_out'], dissolve)
            else:
                fade_in = max(fade_in, dissolve)
        else:
            track = 1
        row = dict(id=id, clip=clip, track=track, rec=rec, **{'in': i}, frames=n, still=still,
                   fade_in=fade_in, fade_out=0, dynamic_zoom=dz, opacity=100, props=props or {})
        if src_frames and src_frames != n:
            row['src_frames'] = src_frames
        self.video.append(row)
        self._shots[id] = row
        self._end = rec + n
        self._last_track = track
        return row

    def start(self, id):
        return self._shots[id]['rec']

    def end(self, id):
        r = self._shots[id]
        return r['rec'] + r['frames']

    @property
    def length(self):
        return self._end

    # ---- overlays (titles, subtitles as PNG, flashes) --------------------------------------
    def overlay(self, track, clip, rec, frames, fade_in=0, fade_out=0, opacity=100, tag=''):
        """A still on a video track above the picture (transparent PNG title, subtitle, white flash)."""
        if track < 2:
            raise ValueError('overlays go on V2 or above, not V1')
        self.video.append(dict(id=tag or clip, clip=clip, track=track, rec=rec, **{'in': 0}, frames=frames, still=True,
                               fade_in=fade_in, fade_out=fade_out, dynamic_zoom=False, opacity=opacity, props={}))

    # ---- sound ------------------------------------------------------------------------------
    def audio(self, track, clip, rec, i, frames, gain=0.0, fade_in=0, fade_out=0, enabled=True, pitch=0.0, tag=''):
        """Any sound: `frames` frames of `clip` from source frame i, placed at timeline frame rec."""
        self.audio_rows.append(dict(id=tag or clip, clip=clip, track=track, rec=rec, **{'in': i}, frames=frames,
                                    gain=gain, fade_in=fade_in, fade_out=fade_out, enabled=enabled, pitch=pitch))

    def clip_sound(self, id, track, i=None, o=None, gain=0.0, fade=2, enabled=True):
        """A shot's own sound, kept in sync with its picture. i/o default to the shot's in and out."""
        s = self._shots[id]
        if s['still']:
            raise ValueError('%s is a still and has no sound' % id)
        i = s['in'] if i is None else i
        o = s['in'] + s['frames'] if o is None else o
        self.audio(track, s['clip'], s['rec'] + (i - s['in']), i, o - i, gain, fade, fade, enabled, tag='sound ' + id)

    def bed(self, track, clip, start, end, gain=0.0, fade_in=0, fade_out=0, loop=240):
        """A looped ambience from start to end, in pieces of `loop` frames."""
        t = start
        while t < end:
            n = min(loop, end - t)
            self.audio(track, clip, t, 0, n, gain, fade_in if t == start else 0, fade_out if t + n >= end else 0,
                       tag='bed ' + clip)
            t += n

    # ---- checks and output ------------------------------------------------------------------
    def clashes(self):
        out = []
        for kind, rows in (('video', self.video), ('audio', self.audio_rows)):
            by = {}
            for r in rows:
                by.setdefault(r['track'], []).append(r)
            for tr, rs in by.items():
                rs = sorted(rs, key=lambda r: r['rec'])
                for a, b in zip(rs, rs[1:]):
                    if b['rec'] < a['rec'] + a['frames']:
                        out.append('%s %d: %s (%d-%d) overlaps %s (starts %d)' % (
                            kind, tr, a['id'], a['rec'], a['rec'] + a['frames'], b['id'], b['rec']))
        return out

    def to_dict(self):
        return dict(timeline=self.timeline, fps=self.fps, width=self.width, height=self.height,
                    strip=self.strip, prefer_bins=self.prefer_bins, length=self.length,
                    video=self.video, audio=self.audio_rows)

    def write(self, path, quiet=False):
        with open(path, 'w') as f:
            json.dump(self.to_dict(), f, indent=1)
        if not quiet:
            fps = self.fps
            for r in self.video:
                if r['track'] <= 2 and r['id'] in self._shots:
                    print('%-8s V%d  %6d  %5.2fs  %s' % (r['id'], r['track'], r['rec'], r['rec'] / fps, r['clip']))
            print('length %d frames = %.2f s; %d video items, %d audio items -> %s' % (
                self.length, self.length / fps, len(self.video), len(self.audio_rows), path))
        c = self.clashes()
        for line in c:
            print('CLASH', line, file=sys.stderr)
        return c
