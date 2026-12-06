"""
build_timeline.py - lay a JSON cut list (written by cutlist.py) on a DaVinci Resolve timeline.

Two ways to run it:

1. From a script runner that already has a `resolve` object (Resolve's Console, or any tool that
   execs a script inside Resolve):

       exec(open('/path/build_timeline.py').read(),
            {'resolve': resolve, 'CUT': '/path/my_film_v01.json', 'LIST': 'video', 'FROM': 0})

   The result is left in the variable RESULT and printed as JSON.

2. From a terminal, with Resolve's external scripting set up (Preferences > System > General >
   External scripting using: Local, and RESOLVE_SCRIPT_API / RESOLVE_SCRIPT_LIB / PYTHONPATH set as
   Resolve's scripting README describes):

       python3 build_timeline.py my_film_v01.json            # video, then audio
       python3 build_timeline.py my_film_v01.json video 0    # one list from one row

Every clip must already be in the current project's media pool. Clips are matched by name without
the file extension (after removing any `strip` substrings in the cut list).

Long cuts: Resolve calls are slow and some runners stop a script after about 60 s. Each call stops
after BUDGET seconds and returns {"next": n}; run it again with FROM = n until next == of.
Run the video list before the audio list. Build into a new, empty timeline: an item appended where
another already sits is head-trimmed, not overwritten.

Every placed item is read back. Anything whose start or length differs from the plan is reported,
so the report says what Resolve did, not what was asked.
"""
import json
import sys
import time

_g = globals()


def _get_resolve():
    r = _g.get('resolve')
    if r is not None:
        return r
    import DaVinciResolveScript as dvr  # noqa: needs Resolve's scripting modules on PYTHONPATH
    r = dvr.scriptapp('Resolve')
    if r is None:
        raise SystemExit('Resolve is not reachable: is it running, with external scripting set to Local?')
    return r


def _name(n, strip):
    for s in strip:
        n = n.replace(s, '')
    for e in ('.mp4', '.mov', '.png', '.jpg', '.jpeg', '.tif', '.tiff', '.wav', '.mp3', '.m4a', '.aif', '.aiff'):
        if n.lower().endswith(e):
            return n[:-len(e)]
    return n


def build(resolve, plan, which, first=0, budget=44.0):
    project = resolve.GetProjectManager().GetCurrentProject()
    if project is None:
        raise SystemExit('No project is open in Resolve.')
    mp = project.GetMediaPool()
    root = mp.GetRootFolder()
    strip = plan.get('strip') or []
    prefer = plan.get('prefer_bins') or []

    # index the media pool by name
    idx, bin_of = {}, {}

    def walk(folder):
        fn = folder.GetName()
        for c in folder.GetClipList() or []:
            k = _name(c.GetName(), strip)
            if k not in idx or (fn in prefer and bin_of[k] not in prefer):
                idx[k] = c
                bin_of[k] = fn
        for s in folder.GetSubFolderList() or []:
            walk(s)
    walk(root)

    # find or create the timeline
    tl = None
    for i in range(1, project.GetTimelineCount() + 1):
        t = project.GetTimelineByIndex(i)
        if t and t.GetName() == plan['timeline']:
            tl = t
            break
    created = False
    if tl is None:
        mp.SetCurrentFolder(root)   # a timeline lives in the current bin; deleting that bin's clips deletes it
        tl = mp.CreateEmptyTimeline(plan['timeline'])
        if tl is None:
            raise SystemExit('Could not create timeline %r' % plan['timeline'])
        created = True
        if plan.get('width') and plan.get('height'):
            tl.SetSetting('useCustomSettings', '1')
            tl.SetSetting('timelineResolutionWidth', str(plan['width']))
            tl.SetSetting('timelineResolutionHeight', str(plan['height']))
            tl.SetSetting('timelineInputResMismatchBehavior', 'scaleToCrop')
    project.SetCurrentTimeline(tl)
    T0 = tl.GetStartFrame()

    rows = plan[which]
    kind = 'video' if which == 'video' else 'audio'
    need = max([r['track'] for r in rows] or [1])
    while tl.GetTrackCount(kind) < need:
        if kind == 'audio':
            tl.AddTrack('audio', 'stereo')
        else:
            tl.AddTrack('video')

    def append(mpi, track, rec, i, n, media_type, use_marks):
        d = {'mediaPoolItem': mpi, 'trackIndex': track, 'recordFrame': T0 + rec, 'mediaType': media_type}
        if use_marks:
            mpi.SetMarkInOut(i, i + n - 1, 'video' if media_type == 1 else 'audio')
        else:
            d['startFrame'] = i
            d['endFrame'] = i + n          # exclusive
        out = mp.AppendToTimeline([d])
        if use_marks:
            mpi.ClearMarkInOut('all')
        it = out[0] if out else None
        if it is None:
            return None, 'append returned nothing'
        if it.GetDuration() != n or it.GetStart() != T0 + rec:
            return it, 'placed %d frames at %d (planned %d at %d)' % (it.GetDuration(), it.GetStart() - T0, n, rec)
        return it, None

    def finish(it, r):
        notes = []
        fi, fo = r.get('fade_in', 0), r.get('fade_out', 0)
        if kind == 'video':
            if r.get('dynamic_zoom') and not it.SetProperty('DynamicZoomEnabled', True):
                notes.append('dynamic zoom failed')
            for k, v in (r.get('props') or {}).items():
                if not it.SetProperty(k, v):
                    notes.append(k + ' failed')
            if r.get('opacity', 100) != 100 and not it.SetProperty('Opacity', float(r['opacity'])):
                notes.append('opacity failed')
        else:
            if r.get('gain'):
                it.SetProperty('AudioVolumeEnabled', True)
                if not it.SetProperty('AudioVolume', float(r['gain'])):
                    notes.append('gain failed')
            if r.get('pitch'):
                it.SetProperty('AudioPitchEnabled', True)
                if not it.SetProperty('AudioPitchSemiTones', float(r['pitch'])):
                    notes.append('pitch failed')
            if r.get('enabled', True) is False and not it.SetClipEnabled(False):
                notes.append('disable failed')
        if (fi or fo) and not it.SetFades({'FadeIn': fi, 'FadeOut': fo}):
            notes.append('fades failed')
        return notes

    report = []
    t0 = time.time()
    mt = 1 if kind == 'video' else 2
    j = first
    while j < len(rows):
        if time.time() - t0 > budget:
            break
        r = rows[j]
        mpi = idx.get(r['clip'])
        if mpi is None:
            report.append([j, r['clip'], 'not in the media pool'])
            j += 1
            continue
        if kind == 'video' and r.get('still'):
            # stills: pieces of 120 frames or less, length set with marks
            t, left, piece = r['rec'], r['frames'], 0
            while left > 0:
                m = min(120, left)
                it, err = append(mpi, r['track'], t, 0, m, 1, True)
                if err:
                    report.append([j, r['clip'], err])
                if it:
                    rr = dict(r)
                    if piece:
                        rr['fade_in'] = 0
                    if left - m > 0:
                        rr['fade_out'] = 0
                    notes = finish(it, rr)
                    if notes:
                        report.append([j, r['clip'], notes])
                t += m
                left -= m
                piece += 1
        elif kind == 'video' and r.get('src_frames'):
            # constant retime: append at the timeline length, then speed up or slow down to fit the source
            n, m = r['src_frames'], r['frames']
            it, err = append(mpi, r['track'], r['rec'], r['in'], m, 1, False)
            if it:
                ok = it.SetSpeed({'Percentage': 100.0 * n / m, 'PitchCorrection': True, 'RippleTimeline': False})
                if not ok:
                    report.append([j, r['clip'], 'speed failed'])
                it.SetProperty('RetimeProcess', resolve.RETIME_OPTICAL_FLOW)
                notes = finish(it, r)
                if notes:
                    report.append([j, r['clip'], notes])
            if err:
                report.append([j, r['clip'], err])
        else:
            it, err = append(mpi, r['track'], r['rec'], r['in'], r['frames'], mt, False)
            if err:
                # some clips only take their in/out from marks: retry that way once
                if it:
                    tl.DeleteClips([it], False)
                it, err = append(mpi, r['track'], r['rec'], r['in'], r['frames'], mt, True)
                report.append([j, r['clip'], 'retried with marks: ' + (err or 'ok')])
            if it:
                notes = finish(it, r)
                if notes:
                    report.append([j, r['clip'], notes])
        j += 1
    return {'timeline': plan['timeline'], 'created': created, 'list': which, 'next': j, 'of': len(rows),
            'report': report, 'seconds': round(time.time() - t0, 1)}


def _main_in_resolve():
    plan = json.load(open(_g['CUT']))
    res = build(_get_resolve(), plan, _g.get('LIST', 'video'), int(_g.get('FROM', 0)), float(_g.get('BUDGET', 44)))
    _g['RESULT'] = res
    print(json.dumps(res))


def _main_cli(argv):
    if len(argv) < 2:
        raise SystemExit('usage: build_timeline.py <cut.json> [video|audio] [from row]')
    plan = json.load(open(argv[1]))
    resolve = _get_resolve()
    lists = [argv[2]] if len(argv) > 2 else ['video', 'audio']
    for which in lists:
        first = int(argv[3]) if len(argv) > 3 else 0
        while True:
            res = build(resolve, plan, which, first, budget=1e9)
            print(json.dumps(res))
            if res['next'] >= res['of']:
                break
            first = res['next']


if 'CUT' in _g:
    _main_in_resolve()
elif __name__ == '__main__':
    _main_cli(sys.argv)
