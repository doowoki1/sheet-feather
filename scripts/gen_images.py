#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SheetFeather 아이콘·OG 이미지 생성 (저장소 내 scripts/)."""
import io
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE.parent

FAVICON_SVG = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <defs>
    <linearGradient id="sfg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#14532d"/>
      <stop offset=".58" stop-color="#1f8a4c"/>
      <stop offset="1" stop-color="#06261a"/>
    </linearGradient>
    <radialGradient id="sfr" cx=".88" cy=".12" r=".72">
      <stop offset="0" stop-color="#f59e0b" stop-opacity=".62"/>
      <stop offset="1" stop-color="#f59e0b" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="sfa" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffe4a3"/>
      <stop offset="1" stop-color="#f59e0b"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="15" fill="url(#sfg)"/>
  <rect width="64" height="64" rx="15" fill="url(#sfr)"/>
  <g fill="none" stroke="#fff" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round">
    <path d="M49 7.6c-9.7-1.2-17 2.8-20.1 9.4-2.1 4.7.3 10.2 5.1 11.8 4.9 1.6 10.4-1.2 12.7-6.2 2.1-4.6 2.3-9.9 1.6-15z"/>
    <path d="M40.5 16.4 14 43.8"/>
    <path d="M14 43.8 12 50.4l6.4-1.2"/>
  </g>
  <rect x="29.5" y="37" width="27" height="20" rx="5" fill="url(#sfa)"/>
  <path d="M36.5 43.6h13M36.5 47.4h13M36.5 51.4h13M43 43.6v11.4" stroke="#06261a" stroke-width="1.9" fill="none" stroke-linecap="round"/>
</svg>
'''

ICON_HTML = ('<!DOCTYPE html><html><head><style>'
             'html,body{margin:0;background:transparent;width:512px;height:512px;overflow:hidden}'
             'svg{display:block;width:512px;height:512px}</style></head><body>'
             + FAVICON_SVG.replace('viewBox="0 0 64 64"', 'viewBox="0 0 64 64" width="512" height="512"')
             + '</body></html>')


def render_icon():
    (OUT / 'favicon.svg').write_text(FAVICON_SVG, encoding='utf-8')
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 512, 'height': 512}, device_scale_factor=1)
        pg.set_content(ICON_HTML)
        png = pg.screenshot(omit_background=True, clip={'x': 0, 'y': 0, 'width': 512, 'height': 512})
        b.close()
    im = Image.open(io.BytesIO(png)).convert('RGBA')
    im.save(OUT / 'icon-512.png')
    im.resize((192, 192), Image.LANCZOS).save(OUT / 'icon-192.png')
    im.resize((180, 180), Image.LANCZOS).save(OUT / 'apple-touch-icon.png')
    im.resize((32, 32), Image.LANCZOS).save(OUT / 'favicon-32.png')
    print('icons done')


def fit_font(draw, text, path, maxw, start):
    size = start
    while size > 18:
        f = ImageFont.truetype(path, size)
        if draw.textlength(text, font=f) <= maxw:
            return f
        size -= 2
    return ImageFont.truetype(path, 18)


def gen_og():
    W, H = 1200, 630
    base = Image.new('RGB', (W, H), (6, 38, 26))
    px = base.load()
    c1, c2, c3 = (4, 24, 16), (14, 74, 46), (31, 138, 76)
    for y in range(H):
        for x in range(W):
            t = min(1.0, max(0.0, (x / W) * 0.55 + (y / H) * 0.45))
            if t < 0.55:
                u = t / 0.55
                c = tuple(int(c1[i] + (c2[i] - c1[i]) * u) for i in range(3))
            else:
                u = (t - 0.55) / 0.45
                c = tuple(int(c2[i] + (c3[i] - c2[i]) * u) for i in range(3))
            px[x, y] = c
    glow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((840, -190, 1420, 360), fill=(245, 158, 11, 120))
    gd.ellipse((-180, 420, 380, 780), fill=(34, 197, 94, 95))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    base = Image.alpha_composite(base.convert('RGBA'), glow).convert('RGB')
    d = ImageDraw.Draw(base)

    f_bold = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'
    f_reg = '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf'
    f_kr = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'

    icon = Image.open(OUT / 'icon-512.png').convert('RGBA').resize((84, 84), Image.LANCZOS)
    base.paste(icon, (70, 52), icon)
    d.text((168, 58), 'SheetFeather', font=ImageFont.truetype(f_bold, 50), fill=(255, 255, 255))
    d.text((171, 116), 'Excel · CSV local tools · 8 free tools · 100% in-browser',
           font=ImageFont.truetype(f_reg, 19), fill=(186, 222, 200))

    lines = [('Excel & CSV tools', (255, 255, 255)), ('that run only', (255, 255, 255)),
             ('in your browser', (255, 214, 130))]
    y = 182
    for txt, col in lines:
        f = fit_font(d, txt, f_bold, 640, 70)
        d.text((70, y), txt, font=f, fill=col)
        y += int(f.size * 1.1)

    d.text((72, y + 16), 'CSV ↔ Excel · JSON · 인코딩 복구 · 합치기 · 쪼개기 · 중복 제거 · 마스킹 · 비교',
           font=ImageFont.truetype(f_kr, 21), fill=(214, 236, 222))
    d.text((72, y + 54), '서버 전송 0% · 로그인 없음 · 무료 무제한 · doowoki1.github.io/sheet-feather',
           font=ImageFont.truetype(f_kr, 18), fill=(152, 196, 170))

    # 오른쪽: 스프레드시트 프리뷰 카드
    cx, cy, cw, ch = 790, 74, 340, 436
    card = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=24, fill=(247, 253, 249, 255), outline=(190, 230, 205, 255), width=3)
    cd.rounded_rectangle((0, 0, cw - 1, 44), radius=24, fill=(14, 58, 37, 255))
    cd.rectangle((0, 24, cw - 1, 44), fill=(14, 58, 37, 255))
    cd.text((16, 13), 'customers_2026.xlsx', font=ImageFont.truetype(f_reg, 15), fill=(216, 239, 225))
    hdr = ImageFont.truetype(f_kr, 13)
    cell = ImageFont.truetype(f_kr, 12)
    cols = [12, 68, 196, 252]
    hdr_txt = ['이름', '연락처', '지역', '상태']
    for i, hx in enumerate(cols):
        cd.text((hx, 56), hdr_txt[i], font=hdr, fill=(15, 61, 34))
    rows = [
        ('홍*동', '010-****-5678', '시흥', '신규', (255, 246, 223)),
        ('김*수', 'kim***@mail.com', '서울', '중복 제거', (255, 246, 223)),
        ('이*영', '010-****-3344', '부천', '마스킹', (255, 246, 223)),
        ('박*준', 'park***@mail.com', '인천', '추가', (230, 249, 238)),
    ]
    ry = 86
    for r in rows:
        cd.rounded_rectangle((8, ry - 4, cw - 8, ry + 26), radius=7, fill=r[4])
        for i in range(4):
            cd.text((cols[i], ry), r[i], font=cell, fill=(11, 36, 24))
        ry += 40
    cd.rounded_rectangle((14, 262, cw - 14, 250 + 40), radius=0, fill=None)
    chips = [('서버 전송 0%', (245, 158, 11), (42, 26, 0)), ('중복 12건 제거', (255, 255, 255), (15, 61, 34)),
             ('개인정보 48건 마스킹', (255, 255, 255), (15, 61, 34)), ('추가 3 · 수정 2', (255, 255, 255), (15, 61, 34))]
    yy = 268
    for txt, bg, fg in chips:
        tw = cd.textlength(txt, font=cell) + 20
        cd.rounded_rectangle((14, yy, 14 + tw, yy + 26), radius=13, fill=bg, outline=(191, 227, 205) if bg == (255, 255, 255) else None)
        cd.text((24, yy + 4), txt, font=cell, fill=fg)
        yy += 34
    base.paste(card, (cx, cy), card)

    out = OUT / 'assets' / 'og.png'
    out.parent.mkdir(parents=True, exist_ok=True)
    base.save(out, 'PNG', optimize=True)
    print('og done', out, base.size)


if __name__ == '__main__':
    render_icon()
    gen_og()
