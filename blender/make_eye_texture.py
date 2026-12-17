"""Almond anime eye for Shinobu - texture matches the Blender eye mesh outline.

The outline is y = ry*sin(t)*(0.55 + 0.45*|sin(t)|), x = rx*cos(t):
pointed corners, full height at the apex. The mesh uses the same formula, so
texture and geometry line up exactly.
"""
from PIL import Image, ImageDraw, ImageFilter
import math

S = 512
CX, CY = S * 0.5, S * 0.5
RX, RY = S * 0.47, S * 0.29
N = 220


def outline(rx=RX, ry=RY, n=N):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = CX + rx * math.cos(t)
        y = CY - ry * math.sin(t) * (0.55 + 0.45 * abs(math.sin(t)))
        pts.append((x, y))
    return pts


img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
almond = outline()
d.polygon(almond, fill=(251, 249, 246, 255))

# iris, clipped by the almond
iris_layer = Image.new('RGBA', (S, S), (0, 0, 0, 0))
idr = ImageDraw.Draw(iris_layer)
icx, icy = CX, CY + S * 0.005
ir = S * 0.225
idr.ellipse([icx - ir - 5, icy - ir - 5, icx + ir + 5, icy + ir + 5], fill=(52, 30, 8, 255))
steps = 60
for i in range(steps, 0, -1):
    r = ir * i / steps
    t = i / steps
    col = (int(252 - 58 * (1 - t)), int(203 - 90 * (1 - t)), int(84 - 62 * (1 - t)), 255)
    idr.ellipse([icx - r, icy - r, icx + r, icy + r], fill=col)

mask = Image.new('L', (S, S), 0)
ImageDraw.Draw(mask).polygon(almond, fill=255)
iris_layer.putalpha(Image.composite(iris_layer.getchannel('A'),
                                    Image.new('L', (S, S), 0), mask))
img = Image.alpha_composite(img, iris_layer)
d = ImageDraw.Draw(img)

# pupil
pr = ir * 0.46
d.ellipse([icx - pr, icy - pr * 1.02, icx + pr, icy + pr * 1.02], fill=(22, 14, 5, 255))

# highlights
hl = Image.new('RGBA', (S, S), (0, 0, 0, 0))
hd = ImageDraw.Draw(hl)
hd.ellipse([icx - ir * 0.68, icy - ir * 0.78, icx - ir * 0.16, icy - ir * 0.26],
           fill=(255, 255, 255, 240))
hd.ellipse([icx + ir * 0.22, icy + ir * 0.18, icx + ir * 0.50, icy + ir * 0.46],
           fill=(255, 255, 255, 160))
img = Image.alpha_composite(img, hl)
d = ImageDraw.Draw(img)

# upper lash: follows the upper almond edge, with an outer wing
lash = Image.new('RGBA', (S, S), (0, 0, 0, 0))
ld = ImageDraw.Draw(lash)
upper = [(CX + RX * math.cos(t), CY - RY * math.sin(t) * (0.55 + 0.45 * abs(math.sin(t))))
         for t in [math.pi * (0.02 + 0.96 * i / 120) for i in range(121)]]
ld.line(upper, fill=(44, 26, 14, 255), width=15, joint='curve')
# wing at the outer corner (+x)
ld.polygon([(CX + RX * 0.94, CY - RY * 0.10),
            (CX + RX * 1.12, CY - RY * 0.34),
            (CX + RX * 0.98, CY + RY * 0.06)], fill=(44, 26, 14, 255))
lash = lash.filter(ImageFilter.GaussianBlur(1.6))
img = Image.alpha_composite(img, lash)
d = ImageDraw.Draw(img)

# lower lash hint
lower = [(CX + RX * math.cos(t), CY - RY * math.sin(t) * (0.55 + 0.45 * abs(math.sin(t))))
         for t in [math.pi * (1.10 + 0.80 * i / 80) for i in range(81)]]
d.line(lower, fill=(108, 70, 48, 120), width=6, joint='curve')

img.save(r'D:\divers\vroid\blender\eye_almond.png')
print('ALMOND_OK')

