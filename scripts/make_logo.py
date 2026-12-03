#!/usr/bin/env python3
"""Gera o logo da Lunar Kitchen (PNG) - lua crescente + estrela, tema escuro."""
import math
from PIL import Image, ImageDraw, ImageFilter

S = 4  # super-sampling
W = H = 256 * S


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def main():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    cx, cy = W // 2, H // 2
    r_out = int(118 * S)
    r_in = int(96 * S)

    # --- Anel externo com gradiente angular (azul -> roxo -> rosa) ---
    steps = 1440
    c_blue = (61, 139, 255)
    c_purple = (147, 112, 219)
    c_pink = (236, 72, 153)
    for i in range(steps):
        a0 = 2 * math.pi * i / steps - math.pi / 2
        a1 = 2 * math.pi * (i + 1.4) / steps - math.pi / 2
        t = i / steps
        if t < 0.5:
            col = lerp(c_blue, c_purple, t * 2)
        else:
            col = lerp(c_purple, c_pink, (t - 0.5) * 2)
        d.arc([cx - r_out, cy - r_out, cx + r_out, cy + r_out],
              math.degrees(a0), math.degrees(a1), fill=col + (255,), width=int(9 * S))

    # --- Fundo circular (noite estrelada) ---
    r_bg = r_in - int(6 * S)
    top = (16, 22, 48)
    bot = (44, 24, 78)
    for y in range(cy - r_bg, cy + r_bg + 1):
        t = (y - (cy - r_bg)) / (2 * r_bg)
        col = lerp(top, bot, t)
        half = math.sqrt(max(0, r_bg * r_bg - (y - cy) ** 2))
        d.line([(cx - half, y), (cx + half, y)], fill=col + (255,))

    # --- Estrelas pequenas dentro do circulo ---
    stars = [(-70, -55, 2.2), (-40, -78, 1.6), (10, -70, 1.4), (55, -40, 2.0),
             (70, 10, 1.5), (-78, 5, 1.7), (-55, 55, 1.4), (30, 62, 1.8),
             (68, 48, 1.3), (-20, 78, 1.5), (0, -30, 1.2), (-60, -20, 1.2)]
    for sx, sy, sr in stars:
        x, y = cx + sx * S, cy + sy * S
        rr = sr * S
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(230, 236, 255, 235))

    # --- Lua crescente ---
    r_moon = int(52 * S)
    mx, my = cx + int(6 * S), cy + int(2 * S)
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([mx - r_moon, my - r_moon, mx + r_moon, my + r_moon], fill=255)
    off = int(30 * S)
    md.ellipse([mx - r_moon + off, my - r_moon - off // 2,
                mx + r_moon + off, my + r_moon - off // 2], fill=0)
    moon = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    mnd = ImageDraw.Draw(moon)
    g_top = (255, 247, 214)   # creme
    g_bot = (255, 200, 120)   # dourado
    for y in range(my - r_moon, my + r_moon + 1):
        t = (y - (my - r_moon)) / (2 * r_moon)
        mnd.line([(mx - r_moon, y), (mx + r_moon, y)], fill=lerp(g_top, g_bot, t) + (255,))
    img.paste(moon, (0, 0), mask)

    # Brilho suave ao redor da lua
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([mx - r_moon, my - r_moon, mx + r_moon, my + r_moon],
               fill=(255, 220, 150, 90))
    glow = glow.filter(ImageFilter.GaussianBlur(10 * S))
    glow.putalpha(glow.split()[3].point(lambda p: int(p * 0.5)))
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # brilho atras so fora da lua: subtrai area da lua via mascara invertida
    inv = Image.new("L", (W, H), 255)
    idr = ImageDraw.Draw(inv)
    idr.ellipse([mx - r_moon, my - r_moon, mx + r_moon, my + r_moon], fill=0)
    glow.putalpha(Image.composite(glow.split()[3], Image.new("L", (W, H), 0), inv))
    out = Image.alpha_composite(base, glow)
    out = Image.alpha_composite(out, img)

    # --- Estrela principal (4 pontas) no canto superior esquerdo da lua ---
    sx, sy = cx - int(46 * S), cy - int(44 * S)
    L = int(20 * S)
    Wd = int(4 * S)
    star = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(star)
    pts_v = [(sx, sy - L), (sx + Wd, sy), (sx, sy + L), (sx - Wd, sy)]
    pts_h = [(sx - L, sy), (sx, sy - Wd), (sx + L, sy), (sx, sy + Wd)]
    sd.polygon(pts_v, fill=(255, 255, 255, 255))
    sd.polygon(pts_h, fill=(255, 255, 255, 255))
    sg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sgd = ImageDraw.Draw(sg)
    sgd.polygon(pts_v, fill=(200, 220, 255, 160))
    sgd.polygon(pts_h, fill=(200, 220, 255, 160))
    sg = sg.filter(ImageFilter.GaussianBlur(6 * S))
    out = Image.alpha_composite(out, sg)
    out = Image.alpha_composite(out, star)

    out = out.resize((256, 256), Image.LANCZOS)
    out.save("/workspace/tools/assets/lunar_logo.png")
    out.resize((64, 64), Image.LANCZOS).save("/workspace/tools/assets/lunar_logo_64.png")
    print("logo gerado")


if __name__ == "__main__":
    main()
