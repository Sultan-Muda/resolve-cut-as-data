# A small example cut: four shots, a dissolve, a held still, synced sound, a looped ambience and a title.
# Run it from the repository folder:  python3 examples/example_cut.py
# It writes examples/example_cut.json; the clip names are placeholders for clips in your media pool.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cutlist import Cut  # noqa: E402

cut = Cut('Example cut v01', fps=24, width=1080, height=1920)

cut.shot('S01', 'Harbour_wide_v02', 0, 120)
cut.shot('S02', 'Boat_arrives_v01', 24, 168, dissolve=12)       # dissolve over the last 12 frames of S01
cut.shot('S03', 'Hands_rope_v03', 0, 72)
cut.still('S04', 'Old_map_scan', 96, dynamic_zoom=True)          # 4 s on a still with Resolve's dynamic zoom
cut.shot('S05', 'Market_walk_v01', 0, 96, src_frames=144)       # 144 source frames over 96: 150 % speed

cut.clip_sound('S01', track=1, gain=-4)
cut.clip_sound('S02', track=2, gain=-2)                          # its own track: it overlaps S01's sound
cut.clip_sound('S03', track=1)
cut.bed(3, 'Harbour_ambience', cut.start('S01'), cut.end('S04'), gain=-14, fade_in=12, fade_out=24)
cut.audio(4, 'Low_drum_once', cut.start('S04') - 2, 0, 48, gain=-6, fade_out=12, tag='drum on the map')

cut.overlay(3, 'Title_v01', cut.start('S01') + 12, 72, fade_in=6, fade_out=6)

here = os.path.dirname(os.path.abspath(__file__))
clashes = cut.write(os.path.join(here, 'example_cut.json'))
sys.exit(1 if clashes else 0)
