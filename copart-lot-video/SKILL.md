---
name: copart-lot-video
description: Turn raw walkaround clips (or lot photos) of a Copart vehicle plus its lot link into a 25-second vertical video for Instagram Reels and TikTok, with the lot's key facts as animated cards, the Copart logo and a summary end card, plus a ready-to-paste social media caption. Use when someone shares car videos or photos with a Copart lot number or link and asks for a lot video, reel, short or clip. English by default, German on request.
---

# Copart lot video

You get raw phone clips, or the lot's photos, and a Copart lot link. You produce a social media caption and one vertical 1080×1920 MP4: a tight cut of the best shots with spec cards over it, ending on a summary card. No voice, no music, no ambient sound.

You do the judgement work (reading the lot, choosing shots, writing card texts and times). `scripts/lotvideo.py` does the mechanical work (contact sheets, cutting, transitions, cards, rendering, layout checks). Never hand-edit video with your own ffmpeg commands when the script covers it.

## Defaults (do not ask about them)

| Setting | Default | Change only when the user asks |
|---|---|---|
| Length | 25 s | any length they name |
| Language | English | German (`"language": "de"`, all texts in German) |
| Transitions | `mixed` for video clips (a different transition at each cut), `dissolve` for lot photos | `cuts`: hard cuts only |
| Logo | on | off when the user says so, or when the footage already shows a Copart logo |
| Sound | none (silent track) | not configurable |

Ask a question only when something essential is missing: no footage, no lot number, or lot data you cannot read (see step 2). Otherwise work straight through and show the result.

## Workflow

Work in a fresh folder. Put the user's files in `media/`. Paths below are relative to this skill's folder; use the real path.

### 1. Check the tools

```
python3 scripts/lotvideo.py check
```

If it says NOT READY: `pip install pillow imageio-ffmpeg` (that also provides ffmpeg), then run check again. If installing is impossible in this environment, tell the user what is missing and stop.

If it prints UPDATE AVAILABLE, pass that line to the user once, at the end of your answer, and carry on with the installed version.

When the user asks to update this skill: reinstall it from https://github.com/ilovefiniki/copart-lot-video-skill the same way skills are installed from a link in this environment (the skill folder is `copart-lot-video/`; the release zip is `copart-lot-video.zip`). Then run `check` and report the new version.

### 2. Get the lot data

```
python3 scripts/lotvideo.py lot <lot number> --out lot.json
```

Copart usually blocks scripts (prints BLOCKED). Then, in this order:
1. If you have a browsing tool, open `https://www.copart.de/lot/<number>` (or the user's link) and read the vehicle details.
2. Otherwise ask the user to paste the lot page text or a screenshot of the details.

Field meanings and German wording: `references/lot-fields.md`.

Rules for facts:
- Only lot data or what is clearly visible in the footage. Never invent power, displacement, trim, auction dates or prices.
- A fact taken from the footage (a "GT" badge, a deployed airbag, a dashboard warning) is fine. List it under `sources` in the plan and mention it to the user.
- Skip any card whose fact is unknown. Fewer true cards beat more guessed ones.
- Keep the odometer unit from the lot (km or mi) and say whether the reading is actual.

### 3. Look at the footage

```
python3 scripts/lotvideo.py sheets media/* --out sheets
```

Open every sheet image (2 frames per second, timestamps in the corner). For each clip, note what it shows and when: exterior angles, visible damage, badges, interior, dashboard and odometer, gearbox, engine bay, wheels. Also note shaky or blurred stretches, a finger over the lens, the camera pointing at the ground, and any Copart logo already in the picture (if there is one, set `"logo": false`).

Phone clips often carry a rotation flag. The script handles it; judge orientation from the sheets.

### 4. Write plan.json

Format: `references/plan-format.md`. Full worked example: `references/example-plan.json` (25 s, 8 shots, 6 cards).

Cut rules:
- The total of all shots (`out - in`) is the target length.
- 6 to 9 shots of 2 to 4.5 s each. Cut out shake, blur and dead frames.
- Story order: strongest exterior first (the damage if it is visible, otherwise the front three-quarter), then side, rear, interior (gearbox, dashboard), engine. End on a calm exterior shot of at least 2.5 s for the end card.
- Two shots from the same clip are fine. Avoid three similar angles in a row.

Card rules:
- Title card from 0 s: chip `Lot <number> · <yard>`, line 1 `<year> <make>`, line 2 `<model>`. It ends with the first shot (about 3.5 to 4 s).
- Then one card per shot, about 0.2 s after the shot starts and ending about 0.2 s before the next. Match the card to the picture: damage on the damaged side, odometer on the interior or dashboard, gearbox on the shifter, engine on the engine bay.
- Priority when there are more facts than shots: primary damage, Run & Drive (or its absence), odometer, secondary damage, gearbox and drive, engine, fuel, documents, keys.
- Styles: `damage` (red) for damage, `ok` (green with a check) for Run & Drive, `default` (yellow) for the rest.
- Values short (max about 14 characters), notes max about 32 characters.
- End card from the last shot's start + 0.8 s: 6 rows (2 columns), up to 3 chips, footer `Lot <number> · copart.de`.

### 5. Render and check

```
python3 scripts/lotvideo.py make plan.json --media media --out lot-<number>.mp4
```

This writes `lot-<number>-cut.mp4` (picture only), `lot-<number>.mp4` (final) and `lot-<number>-qa.jpg`: one frame per card with the Instagram/TikTok UI zones drawn on top (red = shared and TikTok UI, orange = Reels buttons).

Open the QA sheet and check:
- No card text, title or logo inside a coloured zone. Fix with shorter texts, not by moving things.
- Every card matches the shot under it.
- No warnings in the script output.

Fix the plan and run `make` again until it is clean. A run takes about one minute.

### 6. Write the caption

Every video comes with a caption for Instagram, TikTok and Facebook. Use exactly this structure (English):

```
At Copart, from whole cars to damaged vehicles are sold through daily live online auctions – discover this <Make Model Variant>, combining <strength 1>, <strength 2>, and <strength 3>.

Auction Day: <Month D, YYYY | Coming Soon>
Lot: <lot number>

#Copart #CarLovers #CarEdit #carreel #carsale #auction #<Make> #<Model> #<Variant> #<one more fitting tag>
```

- The first sentence is fixed up to "discover this". Use the full model name as Copart lists it plus the variant seen on the car (for example "Ford Mustang GT", "BMW X3 20 xDrive M Sport", "Mercedes-Benz V Marco Polo 300 d").
- The three strengths describe what the model is known for (performance, design, comfort, practicality), in the style "dynamic all-wheel-drive performance, sporty M styling, and premium SUV comfort". Never mention damage, price or condition in this sentence. Base them on facts you have (engine, gearbox, body, trim); stay general where you are unsure.
- Auction Day: the `lot` command prints it ("Auction day for the caption"). "Coming Soon" when no auction date is set.
- Hashtags: the six fixed ones, then 3 to 4 for make, model and variant, no spaces inside a tag.
- German on request (`"language": "de"`): "Bei Copart werden täglich Fahrzeuge vom unbeschädigten Auto bis zum Unfallwagen in Live-Online-Auktionen versteigert – entdecken Sie diesen <Make Model>, der <strength 1>, <strength 2> und <strength 3> vereint." (match diesen/diese/dieses and der/die/das to the model) / "Auktionstag: <D. Monat YYYY | Demnächst>" / "Los: <number>". Same hashtags.
- Put the caption in the plan as `"caption"`; `make` also saves it as `lot-<number>-caption.txt`.

### 7. Deliver

Give the user:
1. The MP4.
2. The caption in a code block, ready to copy.
3. A short report: the length; the facts shown and where each came from (lot data or footage); anything left out because it was unknown; the logo and transition settings.

Offer the usual adjustments in one line: length, German version, hard cuts, no logo, swap a shot.

## Photos instead of video (or mixed)

When the user has no clips, or asks for a photo version, use the lot photos:

```
python3 scripts/lotvideo.py photos <lot number> --out media
```

It downloads `p01.jpg`, `p02.jpg`, ... and writes `media/photos.jpg`, one sheet with every photo and its file name. If it prints BLOCKED, follow its instructions (browsing tool, or ask the user to upload the photos). Open the sheet before planning.

Photo shots in the plan: `{"src": "p14.jpg", "in": 0, "out": 2.8, "x": [0.45, 0.85], "zoom": [1.0, 1.08]}`.
- Each photo fills the whole frame and the camera drifts across it, so the video feels like one continuous move. A 4:3 photo shows about 40% of its width at a time: `x` (0 = left edge, 1 = right edge of the photo) sets where the view starts and ends. Sweep along the car (for example `[0.15, 0.65]`), or start on the important detail. Keep `zoom` between 1.0 and 1.12.
- The first shot is the cover: start it on the damage or the best angle.
- Use `"transitions": "dissolve"` for photo videos (0.4 s cross-fades); `mixed` suits video clips better.
- 2.5 to 3.5 s per photo, 8 to 10 photos for 25 s. Alternate the sweep direction.
- Skip photos of paperwork, plates and stickers, but read them: a sign such as "EX-US-Fahrzeug" is a fact (imported vehicle) for a card, with the photo as its source.
- Full example: `references/example-plan-photos.json`.
