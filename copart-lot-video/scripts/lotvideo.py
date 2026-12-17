#!/usr/bin/env python3
"""Copart lot video: raw walkaround clips (or lot photos) + lot data -> vertical 9:16 video with spec cards.

Commands
  check                                   verify Python, Pillow and ffmpeg; print install hints
  lot <lot number> [--out lot.json]       try to fetch Copart lot data and print a readable summary
  lot --file <saved.json>                 summarise lot JSON saved from a browser
  photos <lot number> --out <dir>         download the lot photos (p01.jpg ...) and a contact sheet
  photos --urls urls.txt --out <dir>      same, from a list of image URLs
  sheets <media...> --out <dir>           contact sheet per clip (2 frames/s, timestamps) to choose shots
  cut <plan.json> --media <dir> --out <cut.mp4>
  render <plan.json> --cut <cut.mp4> --out <final.mp4>
  stills <plan.json> --cut <cut.mp4> --out <sheet.jpg> [--at 1.5,5,9]   frames with app UI zones drawn on top
  make <plan.json> --media <dir> --out <final.mp4>                       cut + render + QA sheet

Only needs Python 3.9+, Pillow and an ffmpeg binary (system ffmpeg, or `pip install imageio-ffmpeg`).
See ../SKILL.md for the workflow and ../references/plan-format.md for plan.json.
"""
import argparse, json, math, os, re, shutil, subprocess, sys, tempfile, urllib.request

VERSION = "0.2.1"
REPO = "ilovefiniki/copart-lot-video-skill"
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
FONT_FILE = os.path.join(ASSETS, "fonts", "PlusJakartaSans-wght.ttf")
LOGO_FILE = os.path.join(ASSETS, "copart-logo.png")

W, H = 1080, 1920
NAVY, YELLOW, RED, GREEN, WHITE = (11, 37, 99), (253, 184, 30), (224, 49, 59), (30, 158, 74), (255, 255, 255)
SOFT = (255, 255, 255, 199)
ACCENT = {"default": YELLOW, "damage": RED, "ok": GREEN}
CARD_LEFT, CARD_TOP, CARD_MAX = 64, 1170, W - 64 * 2
SAFE_TOP = 280

# Approximate Instagram Reels + TikTok UI (2025-26 layouts). Keep text and logos out of these.
UI_ZONES = [
    (0, 0, 1080, 260, "header"),            # Reels title + camera / TikTok tabs + search
    (900, 640, 180, 880, "TikTok buttons"),  # like, comment, share, sound
    (930, 1000, 150, 680, "Reels buttons"),
    (0, 1520, 1080, 400, "caption"),        # username, caption, sound line, progress bar
]

# Transitions for "mixed": used in this order, never the same twice in a row.
MIX = [("smoothleft", 0.3), ("zoomin", 0.35), ("fadewhite", 0.25), ("smoothright", 0.3), ("circleopen", 0.35), ("slideup", 0.3)]


# ─── ffmpeg ────────────────────────────────────────────────────────────────────

def ffmpeg_bin():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("ffmpeg not found. Install it (apt/brew) or run: pip install imageio-ffmpeg")


def run(args, **kw):
    return subprocess.run([ffmpeg_bin(), "-hide_banner", "-v", "error", "-y", *args], check=True, **kw)


def media_info(path):
    """Duration in seconds and whether the file has audio, read from `ffmpeg -i` (no ffprobe needed)."""
    r = subprocess.run([ffmpeg_bin(), "-hide_banner", "-i", path], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
    return {"duration": dur, "audio": "Audio:" in r.stderr, "image": path.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))}


# ─── check ─────────────────────────────────────────────────────────────────────

def cmd_check(_):
    ok = True
    print(f"Python {sys.version.split()[0]}")
    try:
        import PIL
        print(f"Pillow {PIL.__version__}")
    except ImportError:
        ok = False
        print("Pillow missing: pip install pillow")
    exe = shutil.which("ffmpeg")
    if not exe:
        try:
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            pass
    if exe:
        v = subprocess.run([exe, "-version"], capture_output=True, text=True).stdout.split("\n")[0]
        print(f"ffmpeg: {v}")
        filters = subprocess.run([exe, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        if " xfade " not in filters:
            print("warning: this ffmpeg has no xfade filter (needs ffmpeg 4.3+); use \"transitions\": \"cuts\"")
    else:
        ok = False
        print("ffmpeg missing: install it (apt install ffmpeg / brew install ffmpeg) or pip install imageio-ffmpeg")
    for f in (FONT_FILE, LOGO_FILE):
        print(("ok  " if os.path.exists(f) else "MISSING ") + os.path.relpath(f, HERE))
        ok = ok and os.path.exists(f)
    print(f"skill version {VERSION}")
    try:  # update hint; silent when the network is closed
        req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest", headers={"User-Agent": "copart-lot-video"})
        latest = json.loads(urllib.request.urlopen(req, timeout=8).read().decode())["tag_name"].lstrip("v")
        if tuple(int(x) for x in latest.split(".")) > tuple(int(x) for x in VERSION.split(".")):
            print(f"UPDATE AVAILABLE: {latest}. Tell the user they can say: \"Update the copart-lot-video skill from "
                  f"https://github.com/{REPO}\" (it reinstalls from the same link). Manual way: download copart-lot-video.zip "
                  f"from https://github.com/{REPO}/releases/latest and upload it in the skill settings.")
    except Exception:
        pass
    print("READY" if ok else "NOT READY")
    sys.exit(0 if ok else 1)


# ─── lot data ──────────────────────────────────────────────────────────────────

LOT_FIELDS = [  # (key, meaning)
    ("lotNumberStr", "Lot number"), ("lcy", "Year"), ("mkn", "Make"), ("lm", "Model"), ("ltd", "Trim"),
    ("yn", "Yard / location"), ("orr", "Odometer"), ("ouom", "Odometer unit"), ("aobd", "Odometer reading (Actual / Not actual)"),
    ("rfd", "Highlight (Run And Drive / Enhanced / ...)"), ("dd", "Primary damage"), ("sdd", "Secondary damage"),
    ("tsmn", "Transmission"), ("drv", "Drive"), ("ft", "Fuel"), ("cy", "Cylinders"), ("egn_disp", "Displacement (cc, 0 = unknown)"),
    ("egn_pow", "Power (kW, 0 = unknown)"), ("clr", "Colour"), ("bstl", "Body style"), ("hk", "Keys"),
    ("lotStatusCode", "Lot status"), ("psds", "Documents status"), ("add_info", "Seller notes (free text, often German)"),
    ("ad", "Auction date (epoch ms)"), ("las", "Auction status"),
]


def summarise_lot(lot):
    lot = lot.get("data", {}).get("lotDetails", lot) if isinstance(lot, dict) else lot
    lines = []
    for k, label in LOT_FIELDS:
        v = lot.get(k)
        if v in (None, "", 0) and k not in ("orr",):
            continue
        lines.append(f"{label:42} {k:14} {v}")
    lines.append(f"{'Auction day for the caption':42} {'':14} {auction_day(lot)}")
    return lot, "\n".join(lines)


def auction_day(lot, lang="en"):
    """'December 22, 2026' (de: '22. Dezember 2026') from the auction date, or 'Coming Soon' when none is set."""
    import datetime
    ad = lot.get("ad")
    if not ad or str(lot.get("las", "")).upper().startswith("UNASSIGNED"):
        return "Coming Soon" if lang == "en" else "Demnächst"
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(lot.get("tz") or "Europe/Berlin")
    except Exception:
        tz = datetime.timezone(datetime.timedelta(hours=1))
    d = datetime.datetime.fromtimestamp(int(ad) / 1000, tz)
    if lang == "de":
        months = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
        return f"{d.day}. {months[d.month - 1]} {d.year}"
    return d.strftime("%B ") + str(d.day) + d.strftime(", %Y")


def cmd_lot(a):
    if a.file:
        lot, text = summarise_lot(json.load(open(a.file)))
        print(text)
        return
    url = f"https://www.copart.de/public/data/lotdetails/solr/{a.number}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36",
                                               "Accept": "application/json"})
    try:
        body = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
        data = json.loads(body)
    except Exception as e:
        print(f"BLOCKED: Copart did not return lot data to a script ({type(e).__name__}). This is normal (bot protection).")
        print("Use one of these instead:")
        print(f"  1. Open https://www.copart.de/lot/{a.number} with your browsing tool and read the fields from the page.")
        print("  2. Ask the user to paste the lot page text, or a screenshot of the vehicle details.")
        print(f"  3. In a real browser on the lot page, the JSON is at {url}; save it and run: lot --file <saved.json>")
        sys.exit(2)
    lot, text = summarise_lot(data)
    if a.out:
        json.dump(lot, open(a.out, "w"), indent=2, ensure_ascii=False)
    print(text)


def cmd_photos(a):
    """Download the lot's photos (high resolution) as p01.jpg, p02.jpg, ... The image list sits behind Copart's
    bot protection like the lot data; the photos themselves are on a CDN that scripts can read."""
    os.makedirs(a.out, exist_ok=True)
    urls = []
    if a.urls:
        urls = [u.strip() for u in open(a.urls) if u.strip().startswith("http")]
    else:
        api = f"https://www.copart.de/public/data/lotdetails/solr/lot-images/{a.number}"
        req = urllib.request.Request(api, headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36",
                                                   "Accept": "application/json"})
        try:
            data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace"))
            imgs = data["data"]["imagesList"]["IMAGE"]
            urls = [i.get("highResUrl") or i.get("fullUrl") for i in sorted(imgs, key=lambda i: i.get("sequenceNumber", 0))]
        except Exception as e:
            print(f"BLOCKED: Copart did not return the photo list to a script ({type(e).__name__}).")
            print("Use one of these instead:")
            print(f"  1. With a browsing tool on https://www.copart.de/lot/{a.number}: read {api}")
            print("     (JSON, data.imagesList.IMAGE[].highResUrl), save the URLs one per line, run: photos --urls urls.txt --out <dir>")
            print("  2. Ask the user to download the lot photos and upload them.")
            sys.exit(2)
    for i, u in enumerate(urls, 1):
        dest = os.path.join(a.out, f"p{i:02d}.jpg")
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
            f.write(r.read())
    print(f"{len(urls)} photos -> {a.out}")
    if urls:
        cmd_sheets(argparse.Namespace(media=[os.path.join(a.out, f"p{i:02d}.jpg") for i in range(1, len(urls) + 1)],
                                      out=a.out, fps=2, photo_sheet=True))


# ─── contact sheets ────────────────────────────────────────────────────────────

def cmd_sheets(a):
    from PIL import Image, ImageDraw
    os.makedirs(a.out, exist_ok=True)
    font = load_font(600, 22)
    photos = [m for m in a.media if m.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))]
    if photos:  # one sheet with every photo, labelled with its file name
        from PIL import ImageOps
        tw, cols = 320, 6
        ims = [ImageOps.exif_transpose(Image.open(m)).convert("RGB") for m in photos]
        th = max(int(tw * im.height / im.width) for im in ims)
        sheet = Image.new("RGB", (cols * (tw + 4), math.ceil(len(ims) / cols) * (th + 4)), "black")
        for i, (m, im) in enumerate(zip(photos, ims)):
            t = im.resize((tw, int(tw * im.height / im.width)))
            d = ImageDraw.Draw(t)
            label = f"{os.path.basename(m)} {'landscape' if im.width > im.height else 'portrait'}"
            d.rectangle([0, 0, font.getlength(label) + 10, 30], fill=(0, 0, 0))
            d.text((5, 2), label, font=font, fill="white")
            sheet.paste(t, ((i % cols) * (tw + 4), (i // cols) * (th + 4)))
        out = os.path.join(a.out, "photos.jpg")
        sheet.save(out, quality=85)
        print(f"{len(photos)} photos -> {out}")
    for path in a.media:
        info = media_info(path)
        name = os.path.splitext(os.path.basename(path))[0]
        if info["image"]:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            run(["-i", path, "-vf", f"fps={a.fps},scale=240:-2", os.path.join(tmp, "f%04d.png")])
            frames = sorted(os.listdir(tmp))
            if not frames:
                continue
            first = Image.open(os.path.join(tmp, frames[0]))
            fw, fh = first.size
            cols = 8
            rows = math.ceil(len(frames) / cols)
            sheet = Image.new("RGB", (cols * (fw + 4), rows * (fh + 4)), "black")
            for i, f in enumerate(frames):
                im = Image.open(os.path.join(tmp, f)).convert("RGB")
                d = ImageDraw.Draw(im)
                label = f"{i / a.fps:.1f}s"
                d.rectangle([0, 0, font.getlength(label) + 10, 30], fill=(0, 0, 0))
                d.text((5, 2), label, font=font, fill="white")
                sheet.paste(im, ((i % cols) * (fw + 4), (i // cols) * (fh + 4)))
            out = os.path.join(a.out, f"{name}.jpg")
            sheet.save(out, quality=85)
        print(f"{os.path.basename(path)}: {info['duration']:.2f} s, {'has' if info['audio'] else 'no'} audio -> {out}")


# ─── plan ──────────────────────────────────────────────────────────────────────

def load_plan(path):
    p = json.load(open(path))
    p.setdefault("fps", 30)
    p.setdefault("transitions", "mixed")
    p.setdefault("logo", True)
    total = sum(s["out"] - s["in"] for s in p["shots"])
    p["_total"] = round(total, 3)
    if "duration" in p and abs(total - p["duration"]) > 0.05:
        print(f"note: shots add up to {total:.2f} s, plan says duration {p['duration']} s; using {total:.2f} s")
    return p


# ─── cut ───────────────────────────────────────────────────────────────────────

def assign_transitions(p):
    mode = p["transitions"]
    trs = [None]
    for i in range(1, len(p["shots"])):
        s = p["shots"][i]
        if "tr" in s:                                  # explicit per-shot choice wins ("none" = hard cut)
            trs.append(None if s["tr"] in (None, "none") else (s["tr"] if isinstance(s["tr"], dict) else {"type": s["tr"], "d": 0.3}))
        elif mode == "mixed":
            t, d = MIX[(i - 1) % len(MIX)]
            trs.append({"type": t, "d": d})
        elif mode == "dissolve":                       # photo videos: one continuous drift, like a slideshow done right
            trs.append({"type": "fade", "d": 0.4})
        else:
            trs.append(None)
    return trs


def cmd_cut(a, plan=None):
    p = plan or load_plan(a.plan)
    fps = p["fps"]
    segs = []
    for s in p["shots"]:
        src = os.path.join(a.media, s["src"])
        if not os.path.exists(src):
            sys.exit(f"missing media file: {src}")
        info = media_info(src)
        segs.append({**s, "path": src, "info": info, "a": s["in"], "b": s["out"]})
    trs = assign_transitions(p)

    # Transitions are centred on the cut point: shot times and total length stay as planned.
    for i in range(1, len(segs)):
        tr = trs[i]
        if not tr:
            continue
        d, prev, cur = tr["d"], segs[i - 1], segs[i]
        room = (1e9 if prev["info"]["image"] else prev["info"]["duration"] - prev["out"] - 0.04)
        post = min(d / 2, room)
        pre = d - post
        if pre > cur["in"] and not cur["info"]["image"]:
            pre = min(d / 2, cur["in"])
            post = d - pre
        if cur["info"]["image"]:
            pre, post = 0.0, d
        if post > room or (pre > cur["in"] and not cur["info"]["image"]):
            print(f"note: shot {i + 1}: not enough footage around the cut for a {tr['type']} transition, hard cut instead")
            trs[i] = None
            continue
        cur["a"] = cur["in"] - pre
        if cur["info"]["image"]:
            cur["b"] = cur["out"] + pre
        prev["b"] = prev["out"] + post

    tmpdir = tempfile.mkdtemp(prefix="lotvideo-")
    inputs, parts = [], []
    for i, s in enumerate(segs):
        if s["info"]["image"]:
            # Photo: pre-rendered as a short clip with a smooth eased pan/zoom (see photo_clip).
            clip = os.path.join(tmpdir, f"photo{i}.mp4")
            photo_clip(s, s["b"] - s["a"], fps, clip)
            s["path"], s["a"], s["b"] = clip, 0.0, s["b"] - s["a"]
        inputs += ["-i", s["path"]]
        parts.append(f"[{i}:v]trim={s['a']:.3f}:{s['b']:.3f},setpts=PTS-STARTPTS,"
                     f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},setsar=1,format=yuv420p,settb=AVTB[v{i}]")
    cur, length = "v0", segs[0]["b"] - segs[0]["a"]
    used = []
    for i in range(1, len(segs)):
        seg_len = segs[i]["b"] - segs[i]["a"]
        nxt = f"x{i}"
        if trs[i]:
            d = trs[i]["d"]
            parts.append(f"[{cur}][v{i}]xfade=transition={trs[i]['type']}:duration={d}:offset={length - d:.3f}[{nxt}]")
            length += seg_len - d
            used.append(trs[i]["type"])
        else:
            parts.append(f"[{cur}][v{i}]concat=n=2:v=1:a=0[{nxt}]")
            length += seg_len
            used.append("cut")
        cur = nxt
    total = p["_total"]
    # Sound: none. Raw yard footage is wind and voices; a silent AAC track keeps every player and app happy.
    run([*inputs, "-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=48000:cl=stereo",
         "-filter_complex", ";".join(parts), "-map", f"[{cur}]", "-map", f"{len(segs)}:a", "-t", f"{total:.3f}",
         "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", a.out])
    shutil.rmtree(tmpdir, ignore_errors=True)
    print(f"cut: {a.out}  {len(segs)} shots, {total:.2f} s, joins: {', '.join(used) or 'none'}")


PAN = {"right": ([0.35, 0.65], [0.5, 0.5]), "left": ([0.65, 0.35], [0.5, 0.5]),
       "up": ([0.5, 0.5], [0.65, 0.35]), "down": ([0.5, 0.5], [0.35, 0.65]), "none": ([0.5, 0.5], [0.5, 0.5])}


PHOTO_CENTRE_Y = (SAFE_TOP + CARD_TOP) // 2  # fitted photos sit between the logo and the cards


def photo_clip(shot, length, fps, out):
    """Render a photo as a 9:16 clip with an eased move.

    frame: "fill" (default): the photo covers the whole frame and the camera drifts across it (choose x/y so the
           subject stays in view). "fit": the whole photo across the width over a blurred copy of itself
           (only when the full width matters, e.g. a wide damage overview).
    x / y: centre of the view as a fraction of the photo (number or [start, end]).
    zoom:  1 = just covering the frame (fill) or the whole photo (fit); [start, end] for a push in or pull out.
    pan:   shortcut when x / y are not given: left, right, up, down, none."""
    from PIL import Image, ImageOps, ImageFilter, ImageEnhance
    im = ImageOps.exif_transpose(Image.open(shot["path"])).convert("RGB")
    if im.height > 2600:
        im = im.resize((int(im.width * 2600 / im.height), 2600), Image.LANCZOS)
    mode = shot.get("frame", "fill")
    pair = lambda v, d: (v if isinstance(v, list) else [v, v]) if v is not None else d
    if mode == "fit":
        # Small moves: the photo is already whole, so a pan needs a little zoom to have room.
        pan = shot.get("pan", "none")
        px = {"right": [0.46, 0.54], "left": [0.54, 0.46]}.get(pan, [0.5, 0.5])
        py = {"down": [0.46, 0.54], "up": [0.54, 0.46]}.get(pan, [0.5, 0.5])
        zd = [1.1, 1.1] if pan in ("left", "right", "up", "down") else [1.0, 1.08]
    else:
        px, py = PAN.get(shot.get("pan", "right"), PAN["right"])
        zd = [1.0, 1.06]
    xs, ys, zs = pair(shot.get("x"), px), pair(shot.get("y"), py), pair(shot.get("zoom"), zd)

    if mode == "fit":
        fw, fh = W, int(round(W * im.height / im.width))
        cover = max(W / im.width, H / im.height)
        bg = im.resize((int(im.width * cover) + 2, int(im.height * cover) + 2), Image.BILINEAR)
        bg = bg.crop(((bg.width - W) // 2, (bg.height - H) // 2, (bg.width - W) // 2 + W, (bg.height - H) // 2 + H))
        bg = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(40))).enhance(0.45)
        top_y = max(0, PHOTO_CENTRE_Y - fh // 2)

    n = max(1, int(round(length * fps)))
    proc = subprocess.Popen([ffmpeg_bin(), "-hide_banner", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "16",
                             "-preset", "fast", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for k in range(n):
        e = ease_in_out(k / max(1, n - 1))
        z = max(1.0, zs[0] + (zs[1] - zs[0]) * e) if mode == "fit" else zs[0] + (zs[1] - zs[0]) * e
        cx = (xs[0] + (xs[1] - xs[0]) * e) * im.width
        cy = (ys[0] + (ys[1] - ys[0]) * e) * im.height
        if mode == "fit":
            cw, ch = im.width / z, im.height / z
            out_size = (fw, fh)
        else:
            scale = max(W / im.width, H / im.height) * z
            cw, ch = W / scale, H / scale
            out_size = (W, H)
        left = min(max(cx - cw / 2, 0), im.width - cw)
        top = min(max(cy - ch / 2, 0), im.height - ch)
        view = im.transform(out_size, Image.EXTENT, (left, top, left + cw, top + ch), Image.BICUBIC)
        if mode == "fit":
            frame = bg.copy()
            frame.paste(view, (0, top_y))
        else:
            frame = view
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit(f"ffmpeg failed on photo {shot['src']}")


# ─── drawing helpers ───────────────────────────────────────────────────────────

_fonts = {}


def load_font(weight, size):
    from PIL import ImageFont
    key = (weight, int(size))
    if key not in _fonts:
        f = ImageFont.truetype(FONT_FILE, int(size))
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
        _fonts[key] = f
    return _fonts[key]


def text_width(text, font, tracking=0):
    if not tracking:
        return font.getlength(text)
    return sum(font.getlength(ch) for ch in text) + tracking * (len(text) - 1)


def draw_text(img, xy, text, font, fill, tracking=0):
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    x, y = xy
    if not tracking:
        d.text((x, y), text, font=font, fill=fill)
        return
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill)
        x += font.getlength(ch) + tracking


def text_line(text, weight, size, fill, tracking=0, max_w=None, min_size=None, line_h=1.18):
    """One line of text as an RGBA image with a fixed line box. Shrinks to max_w when needed."""
    from PIL import Image
    s = size
    while max_w and text_width(text, load_font(weight, s), tracking) > max_w and s > (min_size or size * 0.5):
        s -= 2
    font = load_font(weight, s)
    w = int(math.ceil(text_width(text, font, tracking))) + 4
    # Centre the span from cap height to the deepest descender (g, j, p, q, y), the same for every text so
    # baselines line up, and grow the box when that span does not fit: descenders are never clipped.
    top = min(font.getbbox("H")[1], font.getbbox(text)[1] if text else 0)
    bottom = max(font.getbbox("gjpqy")[3], font.getbbox(text)[3] if text else 0)
    h = max(int(math.ceil(s * line_h)), bottom - top + 4)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw_text(img, (0, (h - (bottom - top)) // 2 - top), text, font, fill, tracking)
    return img


def check_icon(size, ring=WHITE, tick=NAVY):
    from PIL import Image, ImageDraw
    k = 4
    big = Image.new("RGBA", (size * k, size * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.ellipse([0, 0, size * k - 1, size * k - 1], fill=ring)
    s = size * k / 24
    d.line([(7 * s, 12.5 * s), (10.2 * s, 15.7 * s), (17 * s, 9 * s)], fill=tick, width=int(2.6 * s), joint="curve")
    return big.resize((size, size), Image.LANCZOS)


def shadow_for(size, blur=25, offset=18, alpha=0.35):
    from PIL import Image, ImageDraw, ImageFilter
    pad = blur * 3
    sh = Image.new("RGBA", (size[0] + pad * 2, size[1] + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([pad, pad + offset, pad + size[0], pad + size[1] + offset], fill=(0, 0, 0, int(255 * alpha)))
    return sh.filter(ImageFilter.GaussianBlur(blur)), pad


def shape_shadow(img, blur=10, offset=4, alpha=0.5):
    """Soft shadow that follows the image's own outline (its alpha), not its bounding box."""
    from PIL import Image, ImageFilter
    pad = blur * 3
    a = img.getchannel("A").point(lambda v: int(v * alpha))
    sh = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    mask = Image.new("L", sh.size, 0)
    mask.paste(a, (pad, pad + offset))
    sh.putalpha(mask.filter(ImageFilter.GaussianBlur(blur)))
    return sh, pad


def scale_alpha(img, k):
    if k >= 0.999:
        return img
    a = img.getchannel("A").point(lambda v: int(v * max(0.0, k)))
    out = img.copy()
    out.putalpha(a)
    return out


def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def ease_out(x):
    x = clamp01(x)
    return 1 - (1 - x) ** 3


def ease_in_out(x):
    x = clamp01(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


ENTER, EXIT, RISE, STAGGER = 0.5, 0.23, 0.4, 0.1


# ─── layers ────────────────────────────────────────────────────────────────────

class SpecCard:
    """Yellow/red/green spine, navy body: label / big value / note. Slides in from the left, lines rise."""

    def __init__(self, c, locale):
        self.c, self.a, self.b = c, c["from"], c["to"]
        self.accent = ACCENT.get(c.get("style", "default"), YELLOW)
        self.locale = locale
        inner_max = CARD_MAX - 16 - 34 - 44
        label = c["label"].upper()
        lab = text_line(label, 800, 30, self.accent, tracking=4, max_w=inner_max - (44 if c.get("style") == "ok" else 0), line_h=1.3)
        if c.get("style") == "ok":
            from PIL import Image
            ic = check_icon(30, ring=self.accent, tick=NAVY)
            both = Image.new("RGBA", (lab.width + 44, lab.height), (0, 0, 0, 0))
            both.alpha_composite(ic, (0, (lab.height - 30) // 2))
            both.alpha_composite(lab, (44, 0))
            lab = both
        self.count = bool(c.get("count")) and re.match(r"^[\d.,\s]+$", str(c["value"]).strip()) is not None
        self.value_line = lambda txt: self._value(txt, inner_max)
        val = self.value_line(str(c["value"]))
        lines = [lab, val]
        if c.get("sub"):
            lines.append(text_line(c["sub"], 600, 36, SOFT, max_w=inner_max, min_size=28, line_h=1.3))
        self.lines = lines
        self.w = 16 + 34 + max(l.width for l in lines) + 44
        self.h = 26 + sum(l.height for l in lines) + 6 * (len(lines) - 1) + 30
        self.shadow, self.pad = shadow_for((self.w, self.h))

    def _value(self, txt, inner_max):
        from PIL import Image
        unit = self.c.get("unit")
        if not unit:
            return text_line(txt, 800, 104, WHITE, tracking=-2, max_w=inner_max, line_h=1.08)
        num = text_line(txt, 800, 104, WHITE, tracking=-2, max_w=inner_max - 200, line_h=1.08)
        u = text_line(unit, 800, 56, YELLOW, line_h=1.08)
        img = Image.new("RGBA", (num.width + 18 + u.width, num.height), (0, 0, 0, 0))
        img.alpha_composite(num, (0, 0))
        img.alpha_composite(u, (num.width + 18, num.height - u.height - int(num.height * 0.08)))
        return img

    def counted(self, t):
        raw = str(self.c["value"]).strip()
        digits = re.sub(r"\D", "", raw)
        target = int(digits or 0)
        p = ease_out((t - self.a - 0.1) / 1.5)
        n = round(target * p)
        sep = "." if ("." in raw and "," not in raw) else ","
        s = f"{n:,}".replace(",", sep) if len(digits) > 3 else str(n)
        return self.value_line(s)

    def frame(self, t):
        from PIL import Image
        if not (self.a <= t < self.b):
            return None
        enter = ease_out((t - self.a) / ENTER)
        exit_ = ease_in_out((t - (self.b - EXIT)) / EXIT)
        card = Image.new("RGBA", (self.w, self.h), NAVY + (255,))
        card.paste(self.accent + (255,), (0, 0, 16, self.h))
        y = 26
        for i, line in enumerate(self.lines):
            if i == 1 and self.count:
                line = self.counted(t)
            p = ease_out((t - self.a - 0.07 - i * STAGGER) / RISE)
            dy = int((1 - p) * line.height * 1.05)
            if dy < line.height:
                card.alpha_composite(line.crop((0, 0, line.width, line.height - dy)), (16 + 34, y + dy))
            y += line.height + 6
        reveal = min(1.0, enter)
        if reveal < 1:
            mask = Image.new("L", (self.w, self.h), 0)
            mask.paste(255, (0, 0, max(1, int(self.w * reveal)), self.h))
            card.putalpha(mask)
        alpha = min(1.0, enter * 1.4) * (1 - exit_)
        x = CARD_LEFT + int((1 - enter) * -120 - exit_ * 140)
        layer = Image.new("RGBA", (self.w + self.pad * 2, self.h + self.pad * 2), (0, 0, 0, 0))
        layer.alpha_composite(scale_alpha(self.shadow, alpha * reveal), (0, 0))
        layer.alpha_composite(scale_alpha(card, alpha), (self.pad, self.pad))
        return layer, (x - self.pad, CARD_TOP - self.pad)

    def rest_box(self):
        return (CARD_LEFT, CARD_TOP, CARD_LEFT + self.w, CARD_TOP + self.h)


class Title:
    """Yellow chip + two navy lines. Already in place on frame 0 (the cover), slides out at `until`."""

    def __init__(self, c):
        self.until = c["until"]
        chip = text_line(c["chip"].upper(), 800, 32, NAVY, tracking=3, max_w=CARD_MAX - 44, line_h=1.25)
        self.parts = []
        from PIL import Image
        box = Image.new("RGBA", (chip.width + 44, chip.height + 20), YELLOW + (255,))
        box.alpha_composite(chip, (22, 10))
        self.parts.append((box, 120))
        for txt, size, shift in ((c["line1"], 84, 160), (c["line2"], 104, 220)):
            if not txt:
                continue
            l = text_line(txt, 800, size, WHITE, tracking=-2, max_w=CARD_MAX - 60, line_h=1.1)
            b = Image.new("RGBA", (l.width + 60, l.height + 12), NAVY + (255,))
            b.alpha_composite(l, (30, 4))
            self.parts.append((b, shift))

    def frame(self, t):
        from PIL import Image
        if t >= self.until:
            return None
        exit_ = ease_in_out((t - (self.until - EXIT)) / EXIT)
        h = sum(p.height for p, _ in self.parts) + 14
        w = max(p.width for p, _ in self.parts) + 300
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        y = 0
        for i, (img, shift) in enumerate(self.parts):
            x = 300 - int(exit_ * shift)
            layer.alpha_composite(scale_alpha(img, 1 - exit_), (x, y))
            y += img.height + (14 if i == 0 else 0)
        return layer, (CARD_LEFT - 300, 1020)


class EndCard:
    """Summary over a blurred freeze of the last shot: the screenshot moment."""

    def __init__(self, c, logo):
        from PIL import Image, ImageDraw
        self.at = c["from"]
        pad_x, inner = 48, CARD_MAX - 48 * 2
        logo_w = 0
        logo_img = None
        if logo is not None:
            lh = 78
            logo_img = logo.resize((int(logo.width * lh / logo.height), lh), Image.LANCZOS)
            logo_w = logo_img.width + 24
        kicker = text_line(c.get("kicker", "").upper(), 800, 30, YELLOW, tracking=4, max_w=inner - logo_w, line_h=1.3)
        title = text_line(c["title"], 800, 84, WHITE, tracking=-2, max_w=inner - logo_w, line_h=1.12)
        col_w = (inner - 30) // 2
        self.cells = []
        for k, v in c.get("rows", [])[:6]:
            kk = text_line(k.upper(), 700, 26, SOFT, tracking=3, max_w=col_w, line_h=1.3)
            vv = text_line(v, 800, 50, WHITE, max_w=col_w, min_size=32, line_h=1.2)
            cell = Image.new("RGBA", (col_w, 2 + 14 + kk.height + vv.height), (0, 0, 0, 0))
            cell.paste((255, 255, 255, 46), (0, 0, col_w, 2))
            cell.alpha_composite(kk, (0, 16))
            cell.alpha_composite(vv, (0, 16 + kk.height))
            self.cells.append(cell)
        chips = []
        for ch in c.get("chips", []):
            txt = text_line(ch["text"].upper(), 800, 28, WHITE if ch.get("style") == "ok" else YELLOW, tracking=2, line_h=1.25)
            if ch.get("style") == "ok":
                ic = check_icon(26, ring=WHITE, tick=GREEN)
                b = Image.new("RGBA", (20 + 26 + 12 + txt.width + 20, txt.height + 20), GREEN + (255,))
                b.alpha_composite(ic, (20, (b.height - 26) // 2))
                b.alpha_composite(txt, (58, 10))
            else:
                b = Image.new("RGBA", (18 + txt.width + 18, txt.height + 16), (0, 0, 0, 0))
                ImageDraw.Draw(b).rectangle([0, 0, b.width - 1, b.height - 1], outline=YELLOW + (255,), width=2)
                b.alpha_composite(txt, (18, 8))
            chips.append(b)
        footer = text_line(c.get("footer", ""), 700, 32, WHITE, max_w=inner, line_h=1.3) if c.get("footer") else None

        rows_h = 0
        n_rows = math.ceil(len(self.cells) / 2)
        row_heights = [max(cell.height for cell in self.cells[r * 2:r * 2 + 2]) for r in range(n_rows)]
        rows_h = sum(row_heights) + 26 * max(0, n_rows - 1)
        chips_h = max((b.height for b in chips), default=0)
        h = 16 + 40 + kicker.height + 4 + title.height + 30 + rows_h + (34 + chips_h if chips else 0) + (26 + footer.height if footer else 0) + 44
        self.w, self.h = CARD_MAX, h
        base = Image.new("RGBA", (self.w, self.h), NAVY + (255,))
        base.paste(YELLOW + (255,), (0, 0, self.w, 16))
        y = 16 + 40
        base.alpha_composite(kicker, (pad_x, y))
        y += kicker.height + 4
        base.alpha_composite(title, (pad_x, y))
        if logo_img is not None:
            base.alpha_composite(logo_img, (self.w - 40 - logo_img.width, 16 + 34))
        y += title.height + 30
        self.cell_pos = []
        for r in range(n_rows):
            for cidx in range(2):
                i = r * 2 + cidx
                if i < len(self.cells):
                    self.cell_pos.append((pad_x + cidx * (col_w + 30), y))
            y += row_heights[r] + 26
        y -= 26
        if chips:
            y += 34
            x = pad_x
            for b in chips:
                base.alpha_composite(b, (x, y + (chips_h - b.height) // 2))
                x += b.width + 14
            y += chips_h
        if footer:
            y += 26
            base.alpha_composite(footer, (pad_x, y))
        self.base = base
        self.shadow, self.pad = shadow_for((self.w, self.h), blur=35, offset=30, alpha=0.45)

    def frame(self, t):
        from PIL import Image
        if t < self.at - 0.1:
            return None
        s = t - (self.at - 0.1)
        p = ease_out(s / 0.55)
        card = self.base.copy()
        for i, (cell, pos) in enumerate(zip(self.cells, self.cell_pos)):
            r = ease_out((s - 0.13 - i * 0.08) / RISE)
            if r > 0:
                card.alpha_composite(scale_alpha(cell, r), (pos[0], pos[1] + int((1 - r) * 20)))
        alpha = min(1.0, p * 1.5)
        layer = Image.new("RGBA", (self.w + self.pad * 2, self.h + self.pad * 2), (0, 0, 0, 0))
        layer.alpha_composite(scale_alpha(self.shadow, alpha), (0, 0))
        layer.alpha_composite(scale_alpha(card, alpha), (self.pad, self.pad))
        return layer, (CARD_LEFT - self.pad, 380 + int((1 - p) * 80) - self.pad)


# ─── render ────────────────────────────────────────────────────────────────────

def build_layers(p, cut_path):
    from PIL import Image, ImageFilter, ImageEnhance
    locale = p.get("language", "en")
    logo = Image.open(LOGO_FILE).convert("RGBA") if p.get("logo", True) else None
    end = p.get("end")
    layers = []
    if p.get("title"):
        layers.append(Title(p["title"]))
    layers += [SpecCard(c, locale) for c in p.get("cards", [])]
    endcard = EndCard(end, logo) if end else None

    # Floor gradient so cards read on bright footage.
    floor = Image.new("RGBA", (1, H), (0, 0, 0, 0))
    for y in range(H):
        f = y / H
        a = 0 if f < 0.52 else (0.38 * (f - 0.52) / 0.28 if f < 0.80 else 0.38 - 0.20 * (f - 0.80) / 0.20)
        floor.putpixel((0, y), (0, 0, 0, int(255 * a)))
    floor = floor.resize((W, H))

    end_bg = None
    if end:
        with tempfile.TemporaryDirectory() as tmp:
            still = os.path.join(tmp, "end.png")
            run(["-ss", f"{max(0, end['from'] - 0.07):.3f}", "-i", cut_path, "-frames:v", "1", still])
            im = Image.open(still).convert("RGB").resize((W, H))
        im = im.resize((int(W * 1.06), int(H * 1.06))).crop((int(W * 0.03), int(H * 0.03), int(W * 0.03) + W, int(H * 0.03) + H))
        im = ImageEnhance.Brightness(im.filter(ImageFilter.GaussianBlur(28))).enhance(0.55).convert("RGBA")
        im.alpha_composite(Image.new("RGBA", (W, H), (5, 14, 40, int(255 * 0.35))))
        end_bg = im

    mark = None
    if logo is not None:
        mh = 88
        m = logo.resize((int(logo.width * mh / logo.height), mh), Image.LANCZOS)
        sh, pad = shape_shadow(m, blur=10, offset=4, alpha=0.55)
        mark = Image.new("RGBA", sh.size, (0, 0, 0, 0))
        mark.alpha_composite(sh)
        mark.alpha_composite(m, (pad, pad))
        mark = (mark, (W - 64 - m.width - pad, SAFE_TOP - pad))
    return layers, endcard, floor, end_bg, mark


def compose(t, p, layers, endcard, floor, end_bg, mark):
    from PIL import Image
    frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    end_at = p["end"]["from"] if p.get("end") else 1e9
    hold = ease_in_out((t - (end_at - 0.1)) / 0.4)
    if hold < 1:
        frame.alpha_composite(scale_alpha(floor, 1 - hold))
    if end_bg is not None and hold > 0:
        frame.alpha_composite(scale_alpha(end_bg, hold))
    for l in layers:
        r = l.frame(t)
        if r:
            img, (x, y) = r
            frame.alpha_composite(img, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))
    if endcard:
        r = endcard.frame(t)
        if r:
            img, (x, y) = r
            frame.alpha_composite(img, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))
    if mark and hold < 1:
        frame.alpha_composite(scale_alpha(mark[0], 1 - hold), mark[1])
    return frame


def layout_warnings(p, layers):
    warns = []
    for l in layers:
        if isinstance(l, SpecCard):
            x0, y0, x1, y1 = l.rest_box()
            if x1 > 900:
                warns.append(f"card '{l.c['label']}' is {x1 - x0}px wide; its right edge may sit under the TikTok buttons. Shorten the value or note.")
            if y1 > 1520:
                warns.append(f"card '{l.c['label']}' reaches into the caption area. Shorten the note.")
    return warns


def cmd_render(a, plan=None):
    p = plan or load_plan(a.plan)
    fps, total = p["fps"], p["_total"]
    layers, endcard, floor, end_bg, mark = build_layers(p, a.cut)
    for w in layout_warnings(p, layers):
        print("warning:", w)
    n = int(round(total * fps))
    cmd = [ffmpeg_bin(), "-hide_banner", "-v", "error", "-y", "-i", a.cut,
           "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-filter_complex", "[0:v][1:v]overlay=0:0:format=auto,format=yuv420p[v]",
           "-map", "[v]", "-map", "0:a?", "-t", f"{total:.3f}",
           "-c:v", "libx264", "-crf", "19", "-preset", "medium", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", a.out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    last, last_key = None, None
    for i in range(n):
        t = i / fps
        img = compose(t, p, layers, endcard, floor, end_bg, mark)
        proc.stdin.write(img.tobytes())
        if i % (fps * 5) == 0:
            print(f"render {t:5.1f}/{total:.1f} s", flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        sys.exit("ffmpeg failed while rendering")
    print(f"done: {a.out}  {total:.2f} s, {n} frames")


def cmd_stills(a, plan=None):
    from PIL import Image, ImageDraw
    p = plan or load_plan(a.plan)
    layers, endcard, floor, end_bg, mark = build_layers(p, a.cut)
    for w in layout_warnings(p, layers):
        print("warning:", w)
    if a.at:
        times = [float(x) for x in a.at.split(",")]
    else:  # middle of the title and of every card, plus the end card
        times = [min(1.5, p["title"]["until"] / 2)] if p.get("title") else []
        times += [(c["from"] + c["to"]) / 2 for c in p.get("cards", [])]
        if p.get("end"):
            times.append(min(p["_total"] - 0.1, p["end"]["from"] + 1.2))
    tiles = []
    with tempfile.TemporaryDirectory() as tmp:
        for k, t in enumerate(times):
            f = os.path.join(tmp, f"s{k}.png")
            run(["-ss", f"{t:.3f}", "-i", a.cut, "-frames:v", "1", f])
            base = Image.open(f).convert("RGBA").resize((W, H))
            base.alpha_composite(compose(t, p, layers, endcard, floor, end_bg, mark))
            if not a.clean:
                zones = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                d = ImageDraw.Draw(zones)
                for x, y, w, h, name in UI_ZONES:
                    d.rectangle([x, y, x + w, y + h], fill=(255, 140, 0, 70) if "Reels" in name else (255, 0, 0, 70))
                base.alpha_composite(zones)
                ImageDraw.Draw(base).text((20, 200), f"{t:.1f}s", font=load_font(800, 48), fill="white")
            tiles.append(base.convert("RGB").resize((360, 640)))
    cols = min(len(tiles), 6)
    rows = math.ceil(len(tiles) / cols)
    sheet = Image.new("RGB", (cols * 364, rows * 644), "black")
    for i, im in enumerate(tiles):
        sheet.paste(im, ((i % cols) * 364, (i // cols) * 644))
    sheet.save(a.out, quality=88)
    print(f"stills: {a.out}  ({len(tiles)} frames; red = TikTok/shared UI, orange = Reels buttons)")


def cmd_make(a):
    p = load_plan(a.plan)
    base = os.path.splitext(a.out)[0]
    cut_path = base + "-cut.mp4"
    cmd_cut(argparse.Namespace(plan=a.plan, media=a.media, out=cut_path), p)
    cmd_render(argparse.Namespace(plan=a.plan, cut=cut_path, out=a.out), p)
    cmd_stills(argparse.Namespace(plan=a.plan, cut=cut_path, out=base + "-qa.jpg", at=None, clean=False), p)
    if p.get("caption"):
        with open(base + "-caption.txt", "w", encoding="utf-8") as f:
            f.write(p["caption"].strip() + "\n")
        print(f"caption: {base}-caption.txt")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    s = sub.add_parser("lot"); s.add_argument("number", nargs="?"); s.add_argument("--out"); s.add_argument("--file")
    s = sub.add_parser("photos"); s.add_argument("number", nargs="?"); s.add_argument("--out", required=True); s.add_argument("--urls")
    s = sub.add_parser("sheets"); s.add_argument("media", nargs="+"); s.add_argument("--out", required=True); s.add_argument("--fps", type=float, default=2)
    s = sub.add_parser("cut"); s.add_argument("plan"); s.add_argument("--media", required=True); s.add_argument("--out", required=True)
    s = sub.add_parser("render"); s.add_argument("plan"); s.add_argument("--cut", required=True); s.add_argument("--out", required=True)
    s = sub.add_parser("stills"); s.add_argument("plan"); s.add_argument("--cut", required=True); s.add_argument("--out", required=True)
    s.add_argument("--at"); s.add_argument("--clean", action="store_true", help="no UI zones")
    s = sub.add_parser("make"); s.add_argument("plan"); s.add_argument("--media", required=True); s.add_argument("--out", required=True)
    a = ap.parse_args()
    {"check": cmd_check, "lot": cmd_lot, "photos": cmd_photos, "sheets": cmd_sheets, "cut": cmd_cut, "render": cmd_render,
     "stills": cmd_stills, "make": cmd_make}[a.cmd](a)


if __name__ == "__main__":
    main()
