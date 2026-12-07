[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/wenwijaya/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/wenwijaya/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

Built for the [make.fun bounty "Astral Age Sprint: One Minute of Star Magic"](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c).

# ASTRAL AGE — One Minute of Star Magic

Pilot for an 80s New Age space magic fantasy series: a vertical video,
1080×1920, about 60 seconds, made end to end by its own program.

## The video

Eight shots, one story. A hooded traveller in a violet cloak with gold
trim and amber eyes stands on a chrome ridge under a ringed planet and a
magenta nebula (shot 1), raises a hand and ignites a sigil (shot 2),
passes chrome crystal spires (shot 3), walks through a glowing sigil
gate (shot 4), drifts past a nebula and a chrome orb (shot 5), channels
light into floating crystals (shot 6), looks out over a chrome temple
city under aurora bands (shot 7), and returns to the same ridge — the
same traveller, now holding a star (shot 8).

Everything in it is original and made by this program: every pixel is
drawn procedurally with PIL and numpy (nebula skies, stars, chrome
geometry, glowing sigils, the traveller), and every sound is synthesised
with numpy (slow synth-pad chords Am9–Fmaj7–Cmaj7–G6, a 55 Hz drone, and
pentatonic sparkle plucks). No borrowed footage, art, music, logos, or
characters from other properties; no real people.

## Files

- `make_video.py` — the program that made the video. Run it and it
  writes `video.mp4` and prints its path. Deterministic: fixed seeds
  everywhere, so re-running it rebuilds the same video.
- `video.mp4` — the video itself: H.264 video + AAC audio, 1080×1920,
  30–90 seconds.
- `keyframes.jpg` — the sheet of 8 stills from `video.mp4`, made with
  exactly the competition's ffmpeg/ffprobe commands.
- `main.py` — the entry program: copies `keyframes.jpg` to
  `/output/entry.png` and prints that path. Standard library only.
- `shot-0.png` … `shot-7.png` — the eight shots the video is built
  from, for inspection.

## Rebuild

```
python3 make_video.py
```

Requires Python 3 with PIL and numpy, plus ffmpeg/ffprobe on PATH.
Then the keyframes sheet, with exactly the competition's commands:

```
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 video.mp4)
for i in 0 1 2 3 4 5 6 7; do
  T=$(awk -v i=$i -v d="$D" 'BEGIN { printf "%.3f", (i + 0.5) * d / 8 }')
  ffmpeg -v error -y -ss "$T" -i video.mp4 -frames:v 1 \
    -vf "scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black" still-$i.png
done
ffmpeg -v error -y -i still-%d.png -vf "tile=4x2:padding=4:color=black" -frames:v 1 -q:v 3 keyframes.jpg
```

## Entry

Built for the make.fun bounty "Astral Age Sprint: One Minute of Star
Magic" (`u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c`),
account @wenwwijaya.
