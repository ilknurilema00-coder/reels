#!/usr/bin/env python3
"""Make a 1080x1920 Instagram Reel (MP4, H.264, silent AAC track) from images + text slides.

Usage:
  python3 make_reel.py OUT.mp4 --hook "Plan a calmer 2027" --slides img1.jpg "Caption 1" img2.jpg "Caption 2" ... --end "Link in bio · @paperlunesstudio"
  Options: --bg "#FBF8F3" --ink "#2E2A26" --accent "#5F7A5B" --brand "Paperlune Studio" --sec 2.2

Each slide = image + short caption. First frame shows the hook text big (first 3 seconds matter most).
Keep text short (max ~6 words per line). Uses Pillow + ffmpeg. Fonts: Lora Italic (headings), DM Sans (body), with fallbacks.
"""
import argparse, os, subprocess, tempfile, shutil
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30

def font(paths, size):
    for p in paths:
        if os.path.exists(p):
            try: return ImageFont.truetype(p, size)
            except Exception: pass
    return ImageFont.load_default(size=size)

SERIF = ["/usr/share/fonts/truetype/google-fonts/Lora-Italic-Variable.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"]
SANS = ["/usr/share/fonts/truetype/google-fonts/ofl/dmsans/DMSans[opsz,wght].ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]

def wrap(d, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def text_block(d, text, f, y, fill, maxw=920, lh=1.18):
    for line in wrap(d, text, f, maxw):
        w = d.textlength(line, font=f); d.text(((W - w) / 2, y), line, font=f, fill=fill); y += int(f.size * lh)
    return y

def brand_bar(d, args):
    f = font(SANS, 34); t = args.brand
    cx = W / 2 - d.textlength(t, font=f) / 2
    r = 16; mx, my = cx - 40, 120
    d.ellipse([mx - r, my - r, mx + r, my + r], fill=args.ink)
    d.ellipse([mx - r + 9, my - r - 6, mx + r + 9, my + r - 6], fill=args.bg)
    d.text((cx, 100), t, font=f, fill=args.ink)

def place(base, img_path, box_top=430, max_w=900, max_h=1050, angle=0):
    im = Image.open(img_path).convert("RGB"); im.thumbnail((max_w, max_h))
    sh = Image.new("RGBA", (im.width + 80, im.height + 80), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([40, 50, 40 + im.width, 50 + im.height], fill=(46, 42, 38, 70))
    sh = sh.filter(ImageFilter.GaussianBlur(18)); sh.paste(im, (40, 40))
    if angle: sh = sh.rotate(angle, expand=True, resample=Image.BICUBIC)
    base.paste(sh, ((W - sh.width) // 2, box_top + (max_h - sh.height) // 2), sh)

def frame_hook(args):
    im = Image.new("RGB", (W, H), args.bg); d = ImageDraw.Draw(im); brand_bar(d, args)
    y = text_block(d, args.hook, font(SERIF, 112), 560, args.ink, lh=1.12)
    if args.sub: text_block(d, args.sub, font(SANS, 46), y + 40, args.accent)
    return im

def frame_slide(args, img, cap, i):
    im = Image.new("RGB", (W, H), args.bg); d = ImageDraw.Draw(im); brand_bar(d, args)
    text_block(d, cap, font(SERIF, 72), 220, args.ink)
    place(im, img, angle=(-2 if i % 2 else 2))
    return im

def frame_end(args):
    im = Image.new("RGB", (W, H), args.ink); d = ImageDraw.Draw(im)
    r = 90; cx, cy = W / 2, 720
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=args.bg); d.ellipse([cx - r + 40, cy - r - 30, cx + r + 40, cy + r - 30], fill=args.ink)
    y = text_block(d, args.brand, font(SERIF, 96), 900, args.bg)
    text_block(d, args.end, font(SANS, 50), y + 50, "#A9B8C9")
    return im

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--hook", required=True); ap.add_argument("--sub", default="")
    ap.add_argument("--slides", nargs="+", required=True); ap.add_argument("--end", default="Link in bio")
    ap.add_argument("--bg", default="#FBF8F3"); ap.add_argument("--ink", default="#2E2A26"); ap.add_argument("--accent", default="#5F7A5B")
    ap.add_argument("--brand", default="Paperlune Studio"); ap.add_argument("--sec", type=float, default=2.2)
    a = ap.parse_args()
    pairs = list(zip(a.slides[0::2], a.slides[1::2]))
    tmp = tempfile.mkdtemp()
    frames = [(frame_hook(a), 2.6)] + [(frame_slide(a, p, c, i), a.sec) for i, (p, c) in enumerate(pairs)] + [(frame_end(a), 2.6)]
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as fh:
        for i, (im, dur) in enumerate(frames):
            fp = os.path.join(tmp, f"f{i:02d}.png"); im.save(fp); fh.write(f"file '{fp}'\nduration {dur}\n")
        fh.write(f"file '{fp}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-vf", f"fps={FPS},format=yuv420p,zoompan=z='min(zoom+0.0006,1.04)':d=1:s={W}x{H}:fps={FPS}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-c:a", "aac", "-b:a", "96k", "-shortest",
        "-movflags", "+faststart", a.out], check=True)
    shutil.rmtree(tmp); print("ok", a.out)

if __name__ == "__main__":
    main()
