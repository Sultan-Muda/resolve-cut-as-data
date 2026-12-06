# DaVinci Resolve scripting: what works and what doesn't

Found while building short films by script in DaVinci Resolve Studio 21.1 on macOS, November 2026. Each line was seen to work (or fail) on a real timeline. Things only listed in Resolve's scripting README, and not tried, are marked as untried.

## Timelines

- A new timeline starts at frame 86400 (01:00:00:00 at 24 fps). Keep positions in your plan as offsets and add `timeline.GetStartFrame()` when placing.
- A timeline is created in the media pool's current folder (bin). Deleting that bin's clips deletes the timeline too. Call `mediaPool.SetCurrentFolder(root)` before `CreateEmptyTimeline`.
- Custom resolution: `SetSetting('useCustomSettings', '1')`, then `timelineResolutionWidth` and `timelineResolutionHeight`; `timelineInputResMismatchBehavior` = `scaleToCrop` fills a 9:16 or 4:5 frame from 16:9 sources.

## Appending

- `MediaPool.AppendToTimeline([{...}])` takes `mediaPoolItem`, `startFrame`, `endFrame`, `trackIndex`, `recordFrame` and `mediaType` (1 = picture only, 2 = sound only).
- `endFrame` is exclusive: `startFrame a, endFrame a + m` gives m frames.
- An item appended where another already sits is silently head-trimmed, not overwritten. Put overlapping pieces on another track, and check `GetLeftOffset()` after placing if in doubt.
- A still gets 120 frames whatever `endFrame` says. Set `mediaPoolItem.SetMarkInOut(0, n - 1)`, append with no start or end, then `ClearMarkInOut()`. For holds longer than 120 frames, append in pieces.
- Some clips ignore `startFrame`/`endFrame` and need marks instead. Read every item back (`GetStart()`, `GetDuration()`) and retry with marks when it differs.

## Item properties

- `SetProperty` works for `AudioVolume` (dB, set `AudioVolumeEnabled` first), `AudioPitchSemiTones`, `DynamicZoomEnabled` and `Opacity`.
- `SetClipEnabled(False)` works, so a spare sound can stay on the timeline, switched off.
- `SetFades({'FadeIn': n, 'FadeOut': n})` works on picture and sound items.
- `AddTransition` is unreliable. A dissolve that works: the incoming shot on V2, overlapping the outgoing shot on V1, with a fade-in of the overlap length.
- Untried: pan, tilt, zoom and crop as fixed values (listed in the README).

## Speed

- `TimelineItem.SetSpeed({'Percentage': p, 'PitchCorrection': True, 'RippleTimeline': False})` keeps the item's timeline length and reads further into the source. So append each piece at its timeline length m, then set the speed to 100 × source frames ÷ m. Set `RetimeProcess` to `resolve.RETIME_OPTICAL_FLOW` for smooth motion.
- There is no retime-curve call. A speed ramp by script is a run of short pieces (6 timeline frames each, whole source frames), each at its own speed. Place them picture only, and lay the take's sound as one sound-only piece at the mean speed.
- A retimed piece that reaches the file's last frame comes out one frame short: stop two source frames early. Very fast pieces (over about 3×) can also come out a frame short, so advance the record position from `GetEnd()`, not from the planned length.

## Running scripts

- Resolve calls are slow, and some script runners stop a script after about 60 seconds. Place items in batches and resume from where the last batch stopped.
- If Resolve stops answering a script, a dialog is often open on screen.
- Reading files or listing folders needs a runner that allows `open` and `os`.

## What a script cannot do (21.1)

- Keyframe zoom, position or opacity on the Edit page. Pre-render the move (`stills/kenburns.swift`, or ffmpeg) and use the result as the source, or set keyframes by hand.
- Draw a retime curve, ride clip gain, or set EQ, reverb sends or bus routing.
- Place a subtitle file reliably: an `.srt` appended by script landed after the end of the picture. Drag subtitles in by hand.

## In the API, not yet tried

`TimelineItem.CreateMagicMask('F' | 'B' | 'BI')`, `TimelineItem.Stabilize()`, `TimelineItem.SmartReframe()`, `TimelineItem.AddFusionComp()` with keyframes through the Fusion API, `Graph.SetLUT()`, `Timeline.CreateSubtitlesFromAudio()`. Test on a copy first. Pull requests with results are welcome.

## Files

- Resolve caches stills by path. A file renamed onto an old name can still show the old picture; render to a new name instead.
- In a synced folder (OneDrive, Dropbox), renaming media files in quick succession can create conflict copies.
