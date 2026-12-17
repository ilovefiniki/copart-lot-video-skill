# Copart lot video skill

An AI skill that turns raw walkaround clips (or lot photos) of a Copart vehicle plus its lot link into a 25-second vertical video for Instagram Reels and TikTok: the best shots cut together, the lot's key facts as animated cards, the Copart logo, and a summary card at the end.

You give the assistant the clips and the lot link. It reads the lot, watches the footage, picks the shots, writes the cards, renders the video and checks that nothing sits under the Instagram or TikTok buttons. It asks only when something essential is missing.

Defaults: 25 s, English, a different transition at each cut, Copart logo on, no sound. Ask for German, another length, hard cuts or no logo in plain words.

## Install

The skill lives in the [`copart-lot-video`](copart-lot-video) folder. Download **`copart-lot-video.zip`** from the [latest release](../../releases/latest).

**Claude (claude.ai or the desktop app)**
1. Settings → Capabilities: turn on code execution.
2. Settings → Capabilities → Skills → Upload skill → choose `copart-lot-video.zip`.

**ChatGPT**
Upload `copart-lot-video.zip` where your ChatGPT plan offers skills, or point it at this repository. The skill needs code execution (Python) in the chat.

**Claude Code / Codex / other agents with a terminal**
```
git clone https://github.com/ilovefiniki/copart-lot-video-skill
cp -r copart-lot-video-skill/copart-lot-video ~/.claude/skills/
```

## Use

In a chat, attach the clips and write something like:

> Make a lot video. https://www.copart.de/lot/50757406

Or: "Lot video in German, 20 seconds, no logo."

The result is an MP4 (1080×1920, about 25 MB), a caption for Instagram/TikTok/Facebook ready to copy, and a short report of which facts were shown and where each came from.

## Updating

Uploaded skills do not update themselves, and the assistant cannot replace an installed skill from a chat. When a new version is out, the assistant says so at the start of a run ("UPDATE AVAILABLE"). To update:

- **Claude / ChatGPT:** download the new `copart-lot-video.zip` from the [latest release](../../releases/latest) and upload it again in the skill settings (remove the old one first if it is listed twice).
- **Claude Code / terminal:** `cd copart-lot-video-skill && git pull`, then copy the folder again.

## What it needs

Python 3.9+, Pillow and ffmpeg. The assistant checks this itself and installs what is missing (`pip install pillow imageio-ffmpeg`). A render takes about a minute.

## How it works

| Step | Who |
|---|---|
| Read the lot data (Copart often blocks scripts, so the assistant uses its browser or asks for the page text) | assistant |
| Contact sheets of every clip, 2 frames per second | `scripts/lotvideo.py sheets` |
| Choose shots, write card texts and times in `plan.json` | assistant |
| Cut, transitions, cards, logo, end card, render | `scripts/lotvideo.py make` |
| Check frames against Reels/TikTok UI zones | `scripts/lotvideo.py make` writes a QA sheet; the assistant reviews it |

Plan format: [`references/plan-format.md`](copart-lot-video/references/plan-format.md). Worked example: [`references/example-plan.json`](copart-lot-video/references/example-plan.json).

## Credits

Font: Plus Jakarta Sans, SIL Open Font License (`assets/fonts/OFL.txt`). The Copart logo is a trademark of Copart, Inc., included for Copart's own lot videos.
