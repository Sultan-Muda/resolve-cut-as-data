# resolve-cut-as-data

Write an edit as data, and let a script lay it on a DaVinci Resolve timeline.

These are the tools behind a small series of AI-assisted short films and illustrated history stories. The cut is a short Python plan: shots with in and out frames, dissolves, the sound in sync with each shot, ambience beds, effects and overlays. Running the plan prints where every shot lands and any track clash. A Resolve script then builds the timeline and reads every item back, so you see what Resolve actually did. A change to the cut is a one-line edit and a rebuild, not an afternoon of dragging clips.

Alongside it are small, dependency-free helpers for the work around the edit: camera moves on stills, impact shakes, voice levelling, a peak limiter for the final mix, onset detection for cutting on footsteps or drum hits, and notes on what Resolve's scripting API does and doesn't do.

## What's here

| Path | What it does |
|---|---|
| `cutlist.py` | Write the cut as data: `shot`, `still`, dissolves on alternating V1/V2, `clip_sound`, `audio`, `bed`, `overlay`. Writes a JSON cut list and checks for overlapping items on a track. |
| `resolve/build_timeline.py` | Reads the JSON and builds the timeline in Resolve: stills in 120-frame pieces, constant retimes with optical flow, fades, gain, pitch, opacity, dynamic zoom. Works in batches, reads every item back and reports any difference. |
| `docs/resolve-scripting-notes.md` | What works in Resolve 21.1 scripting, what silently doesn't, and the workarounds. |
| `stills/kenburns.swift` | Renders a still as a 1920×1080 clip with an eased pan and zoom. |
| `stills/shake.swift` | Adds a short decaying camera jolt to a clip at given frames (cannon shots, slams). |
| `video/mux.swift` | Puts a new audio file under a movie's picture without re-encoding. |
| `audio/level_voice.py` | Raises a mono voice WAV and limits its peaks (look-ahead limiter). |
| `audio/master_mix.py` | Linked-stereo peak limiter for a final mix. |
| `audio/measure.py` | Peak, active RMS and length as one JSON line. |
| `audio/envelope.py` | Level over time, to see where a sound sits. |
| `audio/onsets.py` | Times of sound onsets, to cut on footsteps or hits. |
| `examples/example_cut.py` | A small plan using every part of `cutlist.py`. |

## Quick start

```bash
python3 examples/example_cut.py        # writes examples/example_cut.json and prints the shot table
```

Import the clips named in the plan into a Resolve project, then run the builder. From Resolve's Console (Workspace > Console, Py3):

```python
exec(open('/path/to/resolve/build_timeline.py').read(),
     {'resolve': resolve, 'CUT': '/path/to/examples/example_cut.json', 'LIST': 'video', 'FROM': 0})
```

Run it again with `LIST: 'audio'`. If a run stops early, it prints `"next": n`; run again with `FROM: n`.

From a terminal, with Resolve's external scripting enabled (Preferences > System > General) and the scripting environment variables set as Resolve's own scripting README describes:

```bash
python3 resolve/build_timeline.py examples/example_cut.json
```

The Swift tools run with `swift <file> <args>`; each file's first lines give its usage.

## Requirements and limits

- Written and used with DaVinci Resolve Studio 21.1 on macOS. Not yet tested on the free version of Resolve, or on Windows or Linux.
- The Swift tools need macOS (AVFoundation, Core Graphics). `envelope.py` and `onsets.py` use macOS `afconvert` to read non-WAV files.
- The Python tools use only the standard library. The limiters are pure Python and slow on long files.
- Build into a new, empty timeline. Resolve head-trims an item appended on top of another, and the builder does not clear a timeline first.
- Resolve's scripting can't set keyframes on the Edit page, draw retime curves or place subtitle files reliably. See the notes.

## Contributing

Issues and pull requests are welcome, especially results from Resolve features the notes list as untried, and tests on Windows, Linux or the free version.

## Licence

MIT. See `LICENSE`.
