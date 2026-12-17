# plan.json format

All times are seconds in the finished video, except `in`/`out`, which are seconds in the source clip.

```json
{
  "lot": "50757406",
  "language": "en",
  "duration": 25,
  "fps": 30,
  "transitions": "mixed",
  "logo": true,
  "shots": [ ... ],
  "title": { ... },
  "cards": [ ... ],
  "end": { ... },
  "sources": { ... }
}
```

| Key | Meaning |
|---|---|
| `language` | `en` or `de`. The script does not translate: write every text in that language. |
| `duration` | Target length. The real length is the sum of the shots; the script warns when they differ. |
| `transitions` | `mixed` (a different transition at every cut, in a fixed rotation, never the same twice in a row; for video clips), `dissolve` (0.4 s cross-fades; for photo videos) or `cuts` (hard cuts). |
| `logo` | `true`: Copart logo top-right through the video (below the app header) and on the end card. `false`: none. |
| `sources` | Free notes on where facts came from. Not rendered; used for the report to the user. |
| `caption` | The social media caption (see SKILL.md step 6). Not rendered; `make` saves it as `<out>-caption.txt`. |

## shots

```json
{"src": "clip3.mp4", "in": 1.6, "out": 5.0, "why": "side walk, 5.0 badge"}
```

- `src`: file name inside the media folder. Video or photo (`.jpg`, `.png`, `.webp`).
- `in` / `out`: the part of the clip to use. For photos, `in` is 0 and `out` is how long to show it.
- `why`: one line on what the shot shows. Not rendered; it keeps the plan readable.
- Photos only:
  - `frame`: `fill` (default: the photo covers the frame and the camera drifts across it) or `fit` (the whole photo across the width over a blurred copy of itself; leaves empty space, use only when the full width matters).
  - `x`, `y`: centre of the view, 0 to 1 across the photo; a number or `[start, end]`.
  - `zoom`: 1 = the whole photo (`fit`) or just covering the frame (`fill`); `[start, end]` for a push in or pull out. Default `[1.0, 1.06]`; keep it between 1.0 and 1.12.
  - `pan`: shortcut instead of `x`/`y`: `left`, `right`, `up`, `down`.
- `tr` (optional, overrides `transitions` for the cut into this shot): `"none"`, a transition name (`smoothleft`, `smoothright`, `slideup`, `zoomin`, `fadewhite`, `fadeblack`, `circleopen`, `dissolve`, any ffmpeg xfade name), or `{"type": "zoomin", "d": 0.35}`.

Transitions are centred on the cut point, so shot times and card times stay as planned. If a clip has no spare footage around a cut, that cut becomes a hard cut (the script prints a note).

## title

```json
{"chip": "Lot 50757406 · Mannheim", "line1": "2021 Ford", "line2": "Mustang GT", "until": 3.7}
```

Visible from the first frame (it is the cover frame), slides out at `until`.

## cards

```json
{"label": "Primary damage", "value": "Front end", "sub": "Dent on the front wing", "style": "damage", "from": 3.9, "to": 7.1}
{"label": "Odometer", "value": "35,650", "unit": "mi", "count": true, "sub": "Actual reading", "from": 11.85, "to": 14.1}
```

| Key | Meaning |
|---|---|
| `label` | Small caps line on top. |
| `value` | Big line. Keep it to about 14 characters; longer values shrink. |
| `unit` | Optional small yellow unit after the value (km, mi). |
| `count` | `true`: the number counts up from 0 (digits and separators only in `value`). |
| `sub` | Optional note under the value, about 32 characters max. |
| `style` | `default` (yellow), `damage` (red), `ok` (green with a check mark). |
| `from` / `to` | When the card is on screen. Leave 0.15 to 0.25 s between cards. |

Cards sit bottom-left, above the caption area of Reels and TikTok. At most one card on screen at a time.

## end

```json
{
  "from": 22.2,
  "kicker": "2021 Ford",
  "title": "Mustang GT",
  "rows": [["Odometer", "35,650 mi"], ["Engine", "5.0 V8"], ["Gearbox", "Manual · RWD"], ["Fuel", "Petrol"], ["Damage", "Front + side"], ["Documents", "Pending"]],
  "chips": [{"text": "Run & Drive", "style": "ok"}, {"text": "Keys present"}],
  "footer": "Lot 50757406 · copart.de"
}
```

From `from` to the end, the picture freezes on that moment, blurred and darkened, under the summary card. Up to 6 rows (2 columns) and up to 3 chips (`ok` = green with a check, otherwise a yellow outline). Give it at least 2.5 s.
