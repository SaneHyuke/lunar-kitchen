#!/usr/bin/env python3
"""Gera o logo da Lunar Kitchen (PNG).

Conceito: emblema circular tecnologico - anel com gradiente continuo
(ciano -> violeta -> azul -> lima), disco noturno profundo, lua crescente
luminosa e detalhes de "circuito"/estrelas. Renderizado com super-sampling
para bordas suaves.

Uso:
    python3 scripts/make_logo.py

Gera tools/assets/lunar_logo.png (256x256) e lunar_logo_64.png (64x64)
relativos a raiz do repositorio.
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

# --- Configuracao de renderizacao -----------------------------------------
BASE = 256          # tamanho final
S = 4               # super-sampling
W = H = BASE * S    # canvas de trabalho (1024 x 1024)
CX = CY = W // 2

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "tools" / "assets"


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def lerp_rgba(a, b, t):
    return lerp(a, b, t) + (int(a[3] + (b[3] - a[3]) * t),)


def cyclic_color(stops, t):
    """Interpola uma lista ciclica de paradas (pos, (r,g,b))."""
    t = t % 1.0
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        if p0 <= t <= p1:
            local = (t - p0) / (p1 - p0) if p1 > p0 else 0.0
            return lerp(c0, c1, local)
    return stops[-1][1]


def radial_disc(draw, cx, cy, radius, center, edge, steps=280):
    """Disco com gradiente radial (desenha aneis do exterior para o centro)."""
    for i in range(steps, -1, -1):
        t = i / steps
        r = int(radius * t)
        if r <= 0:
            continue
        col = lerp(center, edge, t)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col + (255,))


def add_glow(base, shape_mask, color, blur, strength=0.6):
    """Adiciona um brilho suave (blur) recortado por uma mascara."""
    glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    glow.paste(color + (255,), (0, 0), shape_mask)
    glow = glow.filter(ImageFilter.GaussianBlur(blur))
    alpha = glow.split()[3].point(lambda p: int(p * strength))
    glow.putalpha(alpha)
    return Image.alpha_composite(base, glow)


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)

    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)

    # --- 1. Halo externo muito sutil (profundidade) -----------------------
    halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse([CX - 492, CY - 492, CX + 492, CY + 492], fill=(34, 211, 238, 70))
    halo = halo.filter(ImageFilter.GaussianBlur(46))
    halo.putalpha(halo.split()[3].point(lambda p: int(p * 0.55)))
    canvas = Image.alpha_composite(canvas, halo)

    # --- 2. Anel com gradiente angular continuo (sem emenda) --------------
    ring_stops = [
        (0.00, (34, 211, 238)),    # ciano
        (0.30, (139, 92, 246)),    # violeta
        (0.55, (59, 130, 246)),    # azul
        (0.80, (163, 230, 53)),    # lima
        (1.00, (34, 211, 238)),    # volta ao ciano (seamless)
    ]
    ring_outer = 486
    ring_width = 26
    steps = 1440
    ring_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring_layer)
    for i in range(steps):
        t0 = i / steps
        t1 = (i + 1.6) / steps
        col = cyclic_color(ring_stops, t0)
        a0 = 360.0 * t0 - 90.0
        a1 = 360.0 * t1 - 90.0
        box = [CX - ring_outer, CY - ring_outer, CX + ring_outer, CY + ring_outer]
        rd.arc(box, a0, a1, fill=col + (255,), width=ring_width)

    # brilho do anel
    canvas = add_glow(canvas, ring_layer.split()[3], (70, 200, 255), 18, 0.35)
    canvas = Image.alpha_composite(canvas, ring_layer)
    d = ImageDraw.Draw(canvas)

    # linha interna fina e luminosa
    inner_line_r = ring_outer - ring_width - 2
    d.ellipse(
        [CX - inner_line_r, CY - inner_line_r, CX + inner_line_r, CY + inner_line_r],
        outline=(120, 235, 255, 70), width=max(1, S),
    )

    # --- 3. Disco noturno com gradiente radial ----------------------------
    disc_r = inner_line_r - 16
    disc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(disc)
    radial_disc(dd, CX, CY, disc_r, center=(18, 40, 58), edge=(5, 10, 16),
                steps=300)
    # luz ambiente vinda do canto superior esquerdo
    ambient = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ad = ImageDraw.Draw(ambient)
    ad.ellipse(
        [CX - disc_r, CY - disc_r, CX + disc_r, CY + disc_r],
        fill=(40, 120, 160, 255),
    )
    ambient = ambient.filter(ImageFilter.GaussianBlur(120))
    ambient.putalpha(ambient.split()[3].point(lambda p: int(p * 0.18)))
    disc = Image.alpha_composite(disc, ambient)
    canvas = Image.alpha_composite(canvas, disc)
    d = ImageDraw.Draw(canvas)

    # --- 4. Estrelas / pontos de dados ------------------------------------
    stars = [
        (655, 360, 3.2, 210), (700, 470, 2.0, 170), (610, 300, 1.8, 150),
        (720, 600, 2.6, 190), (560, 700, 2.0, 160), (640, 680, 1.5, 130),
        (760, 410, 1.6, 140), (430, 300, 1.6, 140), (350, 620, 2.2, 165),
        (300, 470, 1.5, 120), (690, 280, 1.3, 120), (520, 250, 1.4, 120),
        (770, 520, 1.3, 110), (400, 740, 1.5, 120),
    ]
    star_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(star_layer)
    for sx, sy, sr, alpha in stars:
        rr = sr * S * 0.62
        sd.ellipse([sx - rr, sy - rr, sx + rr, sy + rr],
                   fill=(225, 248, 255, min(255, int(alpha * 1.25))))
    canvas = add_glow(canvas, star_layer.split()[3], (120, 230, 255), 6, 0.5)
    canvas = Image.alpha_composite(canvas, star_layer)
    d = ImageDraw.Draw(canvas)

    # --- 5. Lua crescente -------------------------------------------------
    moon_r = int(174 * (S / 4))
    mx, my = CX + int(2 * (S / 4)), CY + int(8 * (S / 4))
    cutter_off_x = int(96 * (S / 4))
    cutter_off_y = int(46 * (S / 4))

    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([mx - moon_r, my - moon_r, mx + moon_r, my + moon_r], fill=255)
    md.ellipse(
        [mx - moon_r + cutter_off_x, my - moon_r - cutter_off_y,
         mx + moon_r + cutter_off_x, my + moon_r - cutter_off_y],
        fill=0,
    )

    # gradiente creme -> dourado na lua
    moon_grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(moon_grad)
    top = (255, 250, 224)
    bottom = (255, 198, 112)
    y0, y1 = my - moon_r, my + moon_r
    for y in range(y0, y1 + 1):
        t = (y - y0) / max(1, (y1 - y0))
        gd.line([(mx - moon_r, y), (mx + moon_r, y)], fill=lerp(top, bottom, t) + (255,))

    # brilho suave atras da lua
    canvas = add_glow(canvas, mask, (255, 214, 140), 34, 0.55)
    canvas = Image.alpha_composite(canvas, Image.composite(
        moon_grad, Image.new("RGBA", (W, H), (0, 0, 0, 0)), mask))
    d = ImageDraw.Draw(canvas)

    # realce da borda iluminada (limb light) na parte externa da lua
    rim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rmd = ImageDraw.Draw(rim)
    rmd.arc([mx - moon_r, my - moon_r, mx + moon_r, my + moon_r],
            98, 252, fill=(255, 255, 245, 190), width=max(2, int(4 * (S / 4))))
    canvas = Image.alpha_composite(canvas, Image.composite(
        rim, Image.new("RGBA", (W, H), (0, 0, 0, 0)), mask))
    d = ImageDraw.Draw(canvas)

    # sombra interna sutil no lado da "mordida" para dar volume
    shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shd = ImageDraw.Draw(shade)
    shd.arc([mx - moon_r, my - moon_r, mx + moon_r, my + moon_r],
            300, 70, fill=(180, 120, 40, 90), width=max(3, int(6 * (S / 4))))
    canvas = Image.alpha_composite(canvas, Image.composite(
        shade, Image.new("RGBA", (W, H), (0, 0, 0, 0)), mask))
    d = ImageDraw.Draw(canvas)

    # --- 6. Estrela principal de 4 pontas --------------------------------
    sx, sy = int(342 * (S / 4)), int(330 * (S / 4))
    long_r = int(76 * (S / 4))
    waist = int(11 * (S / 4))

    spark = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    spd = ImageDraw.Draw(spark)
    spd.polygon([(sx, sy - long_r), (sx + waist, sy), (sx, sy + long_r),
                 (sx - waist, sy)], fill=(255, 255, 255, 255))
    spd.polygon([(sx - long_r, sy), (sx, sy - waist), (sx + long_r, sy),
                 (sx, sy + waist)], fill=(255, 255, 255, 255))
    canvas = add_glow(canvas, spark.split()[3], (170, 240, 255), 12, 0.8)
    canvas = Image.alpha_composite(canvas, spark)
    d = ImageDraw.Draw(canvas)

    # pequena estrela secundaria
    sx2, sy2 = int(430 * (S / 4)), int(250 * (S / 4))
    lr2, w2 = int(30 * (S / 4)), int(5 * (S / 4))
    spark2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    s2d = ImageDraw.Draw(spark2)
    s2d.polygon([(sx2, sy2 - lr2), (sx2 + w2, sy2), (sx2, sy2 + lr2),
                 (sx2 - w2, sy2)], fill=(220, 245, 255, 230))
    s2d.polygon([(sx2 - lr2, sy2), (sx2, sy2 - w2), (sx2 + lr2, sy2),
                 (sx2, sy2 + w2)], fill=(220, 245, 255, 230))
    canvas = add_glow(canvas, spark2.split()[3], (150, 230, 255), 8, 0.7)
    canvas = Image.alpha_composite(canvas, spark2)

    # --- 7. Detalhes de "circuito" no disco ------------------------------
    d = ImageDraw.Draw(canvas)
    # arco orbital fino no canto inferior direito
    orbit_box = [CX - 360, CY - 360, CX + 360, CY + 360]
    d.arc(orbit_box, 300, 40, fill=(130, 220, 245, 55),
          width=max(1, int(2 * (S / 4))))
    # pequeno no orbital
    dot_angle = math.radians(28)
    ox = CX + int(360 * math.cos(dot_angle))
    oy = CY + int(360 * math.sin(dot_angle))
    dr = int(5 * (S / 4))
    d.ellipse([ox - dr, oy - dr, ox + dr, oy + dr], fill=(163, 230, 53, 235))

    # --- 8. Finalizacao e export -----------------------------------------
    logo = canvas.resize((BASE, BASE), Image.LANCZOS)
    logo.save(ASSETS / "lunar_logo.png")
    logo.resize((64, 64), Image.LANCZOS).save(ASSETS / "lunar_logo_64.png")
    logo.save(
        ASSETS / "lunar_logo.ico",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    print(f"logo gerado: {ASSETS / 'lunar_logo.png'}")


if __name__ == "__main__":
    main()
