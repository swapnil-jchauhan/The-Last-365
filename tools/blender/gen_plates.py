"""Sixteen number plates on one picture, assets/textures/car_plates.png. Run with ordinary Python (needs Pillow)."""
import os
import random

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W, H = 512, 256
R = random.Random(365)
font = lambda n, size: ImageFont.truetype(os.path.join(os.environ["WINDIR"], "Fonts", n), size)
sheet = Image.new("RGB", (W * 4, H * 4))
for k in range(16):
    im = Image.new("RGB", (W, H), (226, 226, 218))
    d = ImageDraw.Draw(im)
    for y in range(H):                                                     # pale sky over a line of pines
        f = y / H
        d.line([(0, y), (W, y)], fill=(int(198 + 34 * f), int(212 + 20 * f), int(222 + 2 * f)))
    for x in range(-10, W + 20, 17):
        h = R.randint(26, 58)
        d.polygon([(x - 13, 214), (x + 13, 214), (x, 214 - h)], fill=(168, 186, 172))
    d.rounded_rectangle([5, 5, W - 6, H - 6], 22, outline=(40, 62, 52), width=6)
    d.text((W / 2, 36), "PINEHOLLOW", font=font("arialbd.ttf", 40), fill=(34, 70, 52), anchor="mm")
    a = "".join(R.choice("ABCDEFGHJKLMNPRSTUVWXYZ") for _ in range(3))
    text = f"{a} {R.randint(1000, 9999)}"
    f = font("arialnb.ttf" if os.path.exists(os.path.join(os.environ["WINDIR"], "Fonts", "arialnb.ttf")) else "arialbd.ttf", 128)
    for o, c in ((3, (120, 130, 128)), (0, (22, 34, 58))):                  # pressed letters: a soft edge below, ink on top
        d.text((W / 2 + o, 138 + o), text, font=f, fill=c, anchor="mm")
    for x in (70, W - 70):
        for y in (32, H - 30):
            d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=(110, 112, 112), outline=(70, 72, 72))
    sheet.paste(im, (W * (k % 4), H * (k // 4)))
sheet.save(os.path.join(ROOT, "assets", "textures", "car_plates.png"), optimize=True)
