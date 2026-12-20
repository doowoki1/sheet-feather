#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SheetFeather 정적 사이트 빌드 스크립트 (저장소 내 scripts/).

- 저장소 루트에 한국어(/) · 영문(/en/) · 일문(/ja/) 11종 도구 페이지와
  홈·소개·개인정보처리방침·이용약관·사이트맵·src-js/i18n.js 를 생성합니다.
- 자체 JS 원본은 src-js/ 에 두고, 난독화·허용 도메인 잠금 배포본(assets/*.js)은
  scripts/obfuscate.py 가 생성합니다. 이 스크립트는 assets/*.js 를 건드리지 않습니다.
"""
import base64
import hashlib
import html
import json
import posixpath
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from content import ICONS, TOOLS, TOOL_BY_SLUG, SISTER, HOME, ABOUT  # noqa: E402
from content_i18n import UI, I18N  # noqa: E402

OUT = HERE.parent
BASE = 'https://doowoki1.github.io/sheet-feather/'
EMAIL = 'k.doowon@gmail.com'
BUILD_DATE = '2026-12-20'
CSS_V = '4'
LANGS = ['ko', 'en', 'ja']
ACCEPT_TABLE = '.csv,.tsv,.txt,.xlsx,.xls,.ods'
LANG_DIR = {'ko': '', 'en': 'en/', 'ja': 'ja/'}
HTML_LANG = {'ko': 'ko', 'en': 'en', 'ja': 'ja'}
OG_LOCALE = {'ko': 'ko_KR', 'en': 'en_US', 'ja': 'ja_JP'}
HREFLANG = {'ko': 'ko', 'en': 'en', 'ja': 'ja'}

# ── 공용 SVG ──────────────────────────────────────────────
BRAND_SVG = (
    '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.55" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M18.4 2.9c-3.7-.45-6.4 1.05-7.6 3.5-.8 1.8.1 3.8 1.9 4.4 1.9.6 3.9-.45 4.8-2.3.8-1.75.85-3.75.6-5.6z"/>'
    '<path d="M15.2 6.2 4.7 16.6"/><path d="M4.7 16.6 4.1 19l2.4-.5"/>'
    '<g fill="#ffd08a" stroke="none"><rect x="11.6" y="13.4" width="11" height="8.8" rx="2"/></g>'
    '<path d="M14.3 16.2h5.6M14.3 18.5h5.6M17.1 16.2v4.6" stroke="#06261a" stroke-width="1.15" fill="none"/>'
    '</svg>'
)
LOCK_SVG = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            'stroke-linejoin="round" aria-hidden="true"><rect x="4" y="10" width="16" height="10" rx="2"/>'
            '<path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>')
DROP_SVG = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            'stroke-linejoin="round" aria-hidden="true"><path d="M12 16V4M7.5 8.5 12 4l4.5 4.5"/>'
            '<path d="M4 15v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/></svg>')
FILE_SVG = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            'stroke-linejoin="round" aria-hidden="true"><path d="M13.5 3.5H7a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V9z"/>'
            '<path d="M13.5 3.5V9H19"/><path d="M8.5 13h7M8.5 16.5h5"/></svg>')
ICON_LOCK = LOCK_SVG
ICON_SHIELD = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
               'stroke-linejoin="round" aria-hidden="true"><path d="M12 3 5 6v5.2c0 4.4 2.9 7.6 7 9.8 4.1-2.2 7-5.4 7-9.8V6z"/>'
               '<path d="m9 12 2.2 2.2L15.2 10"/></svg>')
ICON_LAYERS = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
               'stroke-linejoin="round" aria-hidden="true"><path d="m12 4 8.5 4.5L12 13 3.5 8.5z"/>'
               '<path d="m3.5 12.5 8.5 4.5 8.5-4.5"/><path d="m3.5 16.5 8.5 4.5 8.5-4.5"/></svg>')
WHY_ICONS = {'lock': ICON_LOCK, 'shield': ICON_SHIELD, 'layers': ICON_LAYERS}


# ── 도우미 ────────────────────────────────────────────────
def A(s):
    return html.escape(str(s), quote=True)


def T(lang, key, **kw):
    s = UI.get(lang, {}).get(key)
    if s is None:
        s = UI['ko'][key]
    for k, v in kw.items():
        s = s.replace('{' + k + '}', str(v))
    return s


def icon_svg(slug):
    return ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICONS[slug] + '</svg>')


def LINK(from_lang, to_lang, page='index'):
    frm = LANG_DIR[from_lang] or '.'
    if page == 'index':
        tgt = LANG_DIR[to_lang] or '.'
        r = posixpath.relpath(tgt, frm)
        return r + '/' if r != '.' else './'
    return posixpath.relpath(LANG_DIR[to_lang] + page, frm)


def ASSET(from_lang, path):
    return posixpath.relpath(path, LANG_DIR[from_lang] or '.')


def ABS(lang, page='index'):
    return BASE + LANG_DIR[lang] + ('' if page == 'index' else page)


def jsonld_blocks(objs):
    blocks, hashes = [], []
    for o in objs:
        body = json.dumps(o, ensure_ascii=False, indent=2).replace('</', '<\\/')
        text = '\n' + body + '\n'
        blocks.append('<script type="application/ld+json">' + text + '</script>')
        hashes.append("'sha256-" + base64.b64encode(hashlib.sha256(text.encode('utf-8')).digest()).decode() + "'")
    return '\n'.join(blocks), hashes


def plain(s):
    import re
    return re.sub(r'<[^>]+>', '', s).replace('&amp;', '&')


def faq_ld(faqs):
    return {
        '@context': 'https://schema.org', '@type': 'FAQPage',
        'mainEntity': [
            {'@type': 'Question', 'name': plain(q), 'acceptedAnswer': {'@type': 'Answer', 'text': plain(a)}}
            for q, a in faqs
        ],
    }


def crumbs_ld(lang, items):
    return {
        '@context': 'https://schema.org', '@type': 'BreadcrumbList',
        'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'name': name, 'item': ABS(lang, page)}
            for i, (name, page) in enumerate(items)
        ],
    }


def app_ld(lang, tool):
    i = LANGS.index(lang)
    ti = tool['i18n'][lang]
    return {
        '@context': 'https://schema.org', '@type': 'SoftwareApplication',
        'name': 'SheetFeather ' + tool['name'][i],
        'applicationCategory': 'BusinessApplication',
        'operatingSystem': 'Any (web browser)',
        'browserRequirements': 'Requires JavaScript and HTML5',
        'url': ABS(lang, tool['slug'] + '.html'),
        'description': ti['desc'],
        'inLanguage': HREFLANG[lang],
        'isAccessibleForFree': True,
        'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD'},
        'publisher': {'@type': 'Organization', 'name': 'SheetFeather', 'url': BASE},
    }


def website_ld(lang, desc):
    return {
        '@context': 'https://schema.org', '@type': 'WebSite',
        'name': 'SheetFeather',
        'alternateName': {'ko': 'SheetFeather 엑셀·CSV 도구', 'en': 'SheetFeather spreadsheet tools', 'ja': 'SheetFeather Excel・CSV ツール'}[lang],
        'url': ABS(lang, 'index'), 'description': desc, 'inLanguage': HREFLANG[lang],
    }


def csp_content(hashes):
    script = "'self'" + ((' ' + ' '.join(hashes)) if hashes else '')
    return ("default-src 'none'; script-src " + script + "; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; media-src 'none'; connect-src 'none'; font-src 'self'; "
            "worker-src 'self' blob:; manifest-src 'self'; object-src 'none'; base-uri 'none'; "
            "form-action 'none'; frame-src 'none'")


# ── 페이지 껍데기 ──────────────────────────────────────────
SKIP = {'ko': '본문으로 바로가기', 'en': 'Skip to content', 'ja': '本文へスキップ'}


def head(lang, page, title, desc, lds, alt_langs=('ko', 'en', 'ja'), noindex=False, keywords=''):
    ld_html, hashes = jsonld_blocks(lds) if lds else ('', [])
    a = lambda p: ASSET(lang, p)
    robots = '\n<meta name="robots" content="noindex">' if noindex else ''
    parts = [
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta http-equiv="Content-Security-Policy" content="' + A(csp_content(hashes)) + '">',
        '<meta name="referrer" content="strict-origin-when-cross-origin">' + robots,
        '<title>' + A(title) + '</title>',
        '<meta name="description" content="' + A(desc) + '">',
    ]
    if keywords:
        parts.append('<meta name="keywords" content="' + A(keywords) + '">')
    parts += [
        '<link rel="canonical" href="' + A(ABS(lang, page)) + '">',
        '<link rel="apple-touch-icon" sizes="180x180" href="' + a('apple-touch-icon.png') + '">',
        '<link rel="manifest" href="' + a('manifest.webmanifest') + '">',
    ]
    for code in alt_langs:
        parts.append('<link rel="alternate" hreflang="' + code + '" href="' + A(ABS(code, page)) + '">')
    parts.append('<link rel="alternate" hreflang="x-default" href="' + A(ABS('ko', page)) + '">')
    parts += [
        '<meta name="theme-color" content="#14532d">',
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="SheetFeather">',
        '<meta property="og:title" content="' + A(title) + '">',
        '<meta property="og:description" content="' + A(desc) + '">',
        '<meta property="og:url" content="' + A(ABS(lang, page)) + '">',
        '<meta property="og:image" content="' + A(BASE + 'assets/og.png') + '">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:image:alt" content="SheetFeather — Excel · CSV local tools">',
        '<meta property="og:locale" content="' + OG_LOCALE[lang] + '">',
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:title" content="' + A(title) + '">',
        '<meta name="twitter:description" content="' + A(desc) + '">',
        '<meta name="twitter:image" content="' + A(BASE + 'assets/og.png') + '">',
        '<link rel="icon" href="' + a('favicon.ico') + '" sizes="any">',
        '<link rel="icon" href="' + a('favicon.svg') + '" type="image/svg+xml">',
        '<link rel="icon" href="' + a('favicon-32.png') + '" sizes="32x32" type="image/png">',
        '<link rel="stylesheet" href="' + a('assets/style.css') + '?v=' + CSS_V + '">',
    ]
    if ld_html:
        parts.append(ld_html)
    return '<head>\n' + '\n'.join(parts) + '\n</head>'


TOPLINE = {
    'ko': ('서버 전송 0% · 엑셀·CSV가 기기 밖으로 나가지 않습니다', '가입 없음 · 무료 · 무제한'),
    'en': ('0% uploaded — your spreadsheets never leave this device', 'No sign-up · Free · Unlimited'),
    'ja': ('送信 0% · Excel・CSV が端末の外に出ません', '登録不要 · 無料 · 無制限'),
}
NAV = {
    'ko': {'menu': '도구 메뉴', 'tools': '데이터 도구', 'about': '소개', 'faq': '자주 묻는 질문', 'sub': '엑셀·CSV 도구 11종', 'lang': '언어'},
    'en': {'menu': 'Tool menu', 'tools': 'Data tools', 'about': 'About', 'faq': 'FAQ', 'sub': '11 Excel · CSV tools', 'lang': 'Language'},
    'ja': {'menu': 'ツールメニュー', 'tools': 'データツール', 'about': 'About', 'faq': 'よくある質問', 'sub': 'Excel・CSV ツール 11 種', 'lang': '言語'},
}
FOOT = {
    'ko': {
        'tagline': '브라우저에서만 실행되는 무료 엑셀·CSV 데이터 도구 11종. 가입도 워터마크도 서버 업로드도 없습니다.',
        'tools': '데이터 도구', 'policy': '정책', 'sister': '자매 사이트',
        'privacy': '개인정보처리방침', 'terms': '이용약관', 'about': '소개',
        'sister_lbl': ('ImgFeather (imgfeather.com)', 'MP3Feather', 'ClipFeather'),
        'copy': '© 2026 SheetFeather · 모든 처리는 브라우저에서 실행됩니다.',
    },
    'en': {
        'tagline': 'Eleven free Excel & CSV tools that run only in your browser. No sign-up, no watermark, no uploads.',
        'tools': 'Data tools', 'policy': 'Policies', 'sister': 'Sister sites',
        'privacy': 'Privacy Policy', 'terms': 'Terms of Use', 'about': 'About',
        'sister_lbl': ('ImgFeather (imgfeather.com)', 'MP3Feather', 'ClipFeather'),
        'copy': '© 2026 SheetFeather · Everything runs in your browser.',
    },
    'ja': {
        'tagline': 'ブラウザ内だけで動く無料 Excel・CSV データツール 11 種。登録も透かしもアップロードもありません。',
        'tools': 'データツール', 'policy': 'ポリシー', 'sister': '姉妹サイト',
        'privacy': 'プライバシーポリシー', 'terms': '利用規約', 'about': 'About',
        'sister_lbl': ('ImgFeather (imgfeather.com)', 'MP3Feather', 'ClipFeather'),
        'copy': '© 2026 SheetFeather · すべての処理はブラウザ内で実行されます。',
    },
}

# 기본은 3개 언어 모두에 같은 페이지가 존재. 예외만 여기에 지정.
PAGE_ALT = {'404.html': ('ko',)}


def alt_langs_for(page):
    return PAGE_ALT.get(page, ('ko', 'en', 'ja'))


def topline(lang):
    t = TOPLINE[lang]
    return ('<div class="topline"><div class="wrap"><span><b>' + t[0] + '</b></span>'
            '<span class="dot opt-hide" aria-hidden="true">·</span><span class="opt-hide">' + t[1] + '</span>'
            '<span class="spacer" aria-hidden="true"></span>'
            '<a href="' + SISTER['img'][lang if lang != 'ko' else 'ko'] + '" rel="noopener">ImgFeather ↗</a>'
            '<span class="dot opt-hide" aria-hidden="true">·</span>'
            '<a href="' + SISTER['mp3'][lang] + '" rel="noopener">MP3Feather ↗</a>'
            '<span class="dot opt-hide" aria-hidden="true">·</span>'
            '<a href="' + SISTER['clip'][lang] + '" rel="noopener">ClipFeather ↗</a></div></div>')


def lang_switch(lang, page, alt_langs):
    n = NAV[lang]
    links = []
    for code in LANGS:
        cls = 'lang-link is-on' if code == lang else 'lang-link'
        cur = ' aria-current="true"' if code == lang else ''
        full = {'ko': 'KO', 'en': 'EN', 'ja': '日本語'}[code]
        short = {'ko': '한', 'en': 'EN', 'ja': '日'}[code]
        inner = '<span class="lg-full">' + full + '</span><span class="lg-short" aria-hidden="true">' + short + '</span>'
        if code == lang:
            href = LINK(lang, lang, page)
        elif code in alt_langs:
            href = LINK(lang, code, page)
        else:
            href = LINK(lang, code, 'index')
        links.append('<a class="' + cls + '" href="' + href + '" hreflang="' + code + '" lang="' + code + '"' + cur + '>' + inner + '</a>')
    return '<div class="lang-switch" role="group" aria-label="' + A(n['lang']) + '">' + ''.join(links) + '</div>'


def header(lang, page):
    n = NAV[lang]
    i = LANGS.index(lang)
    dd = []
    for t in TOOLS:
        cur = ' aria-current="page"' if page == t['slug'] + '.html' else ''
        dd.append('<a href="' + LINK(lang, lang, t['slug'] + '.html') + '"' + cur + '>'
                  '<span class="dd-ico tone-' + str(t['tone']) + '" aria-hidden="true">' + icon_svg(t['slug']) + '</span>'
                  '<span class="dd-label">' + t['name'][i] + '</span></a>')
    about_cur = ' aria-current="page"' if page == 'about.html' else ''
    return (
        '<header class="site-header">\n  <div class="wrap nav-bar">\n'
        '    <a class="brand" href="' + LINK(lang, lang, 'index') + '">'
        '<span class="brand-mark" aria-hidden="true">' + BRAND_SVG + '</span>'
        'SheetFeather <small>' + n['sub'] + '</small></a>\n'
        '    <nav class="nav-links" aria-label="' + A(n['menu']) + '">\n'
        '      <div class="nav-dd"><button type="button" class="nav-dd-btn" aria-expanded="false" aria-controls="dd-tools">'
        + n['tools'] + ' <span class="caret" aria-hidden="true">▾</span></button>'
        '<div class="dd-menu" id="dd-tools" hidden><p class="dd-title">' + n['tools'] + '</p>'
        '<div class="dd-grid">' + ''.join(dd) + '</div></div></div>\n'
        '      <a class="nav-link" href="' + LINK(lang, lang, 'index') + '#faq">' + n['faq'] + '</a>\n'
        '      <a class="nav-link" href="' + LINK(lang, lang, 'about.html') + '"' + about_cur + '>' + n['about'] + '</a>\n'
        '    </nav>\n    ' + lang_switch(lang, page, alt_langs_for(page)) + '\n  </div>\n</header>'
    )


def footer(lang, page):
    f = FOOT[lang]
    i = LANGS.index(lang)
    tool_links = ''.join('<a href="' + LINK(lang, lang, t['slug'] + '.html') + '">' + t['name'][i] + '</a>' for t in TOOLS)
    lang_links = []
    for code in LANGS:
        cur = ' aria-current="true"' if code == lang else ''
        href = LINK(lang, code, page) if (code == lang or code in alt_langs_for(page)) else LINK(lang, code, 'index')
        lang_links.append('<a href="' + href + '" hreflang="' + code + '" lang="' + code + '"' + cur + '>' + {'ko': '한국어', 'en': 'English', 'ja': '日本語'}[code] + '</a>')
    return (
        '<footer class="site-footer">\n <div class="wrap foot-inner">\n  <div class="foot-top">\n'
        '   <div class="foot-brand"><a class="brand" href="' + LINK(lang, lang, 'index') + '">'
        '<span class="brand-mark" aria-hidden="true">' + BRAND_SVG + '</span>SheetFeather <small>' + NAV[lang]['sub'] + '</small></a>'
        '<p>' + f['tagline'] + '</p></div>\n'
        '   <div class="foot-cols"><div><p class="foot-title">' + f['tools'] + '</p>'
        '<nav class="foot-links" aria-label="' + A(f['tools']) + '">' + tool_links + '</nav></div>'
        '<div><p class="foot-title">' + f['policy'] + '</p>'
        '<nav class="foot-links" aria-label="' + A(f['policy']) + '">\n'
        '<a href="' + LINK(lang, lang, 'about.html') + '">' + f['about'] + '</a>'
        '<a href="' + LINK(lang, lang, 'privacy.html') + '">' + f['privacy'] + '</a>'
        '<a href="' + LINK(lang, lang, 'terms.html') + '">' + f['terms'] + '</a></nav></div></div>\n'
        '  </div>\n'
        '  <nav class="foot-links foot-legal" aria-label="' + A(f['sister']) + '">'
        '<a href="' + SISTER['img'][lang] + '" rel="noopener">' + f['sister_lbl'][0] + ' ↗</a><span aria-hidden="true">·</span>'
        '<a href="' + SISTER['mp3'][lang] + '" rel="noopener">' + f['sister_lbl'][1] + ' ↗</a><span aria-hidden="true">·</span>'
        '<a href="' + SISTER['clip'][lang] + '" rel="noopener">' + f['sister_lbl'][2] + ' ↗</a></nav>\n'
        '  <nav class="foot-links foot-lang" aria-label="' + A(NAV[lang]['lang']) + '">' + '<span aria-hidden="true">·</span>'.join(lang_links) + '</nav>\n'
        '  <p class="foot-copy">' + f['copy'] + '</p>\n </div>\n</footer>'
    )


def sister_banner(lang):
    i = LANGS.index(lang)
    kick = {'ko': '자매 사이트', 'en': 'Sister sites', 'ja': '姉妹サイト'}[lang]
    cards = []
    for key in ('img', 'mp3', 'clip'):
        s = SISTER[key]
        cards.append(
            '<div class="sister-card ' + s['cls'] + '"><div class="sister-body">'
            '<span class="sister-kicker">' + kick + '</span>'
            '<h2>' + s['title'][i] + '</h2><p>' + s['body'][i] + '</p></div>'
            '<a class="btn" href="' + s[lang] + '" target="_blank" rel="noopener noreferrer">' + s['cta'][i] + ' ↗</a></div>'
        )
    return '<section class="sister" aria-label="' + A(kick) + '">\n' + '\n'.join(cards) + '\n</section>'


def page_html(lang, page, title, desc, lds, main_html, scripts, alt_langs=('ko', 'en', 'ja'),
              noindex=False, body_class='', keywords=''):
    sc = '\n'.join('<script src="' + ASSET(lang, f) + '"></script>' for f in scripts)
    return (
        '<!DOCTYPE html>\n<html lang="' + HTML_LANG[lang] + '">\n' + head(lang, page, title, desc, lds, alt_langs, noindex, keywords)
        + '\n<body' + (' class="' + body_class + '"' if body_class else '') + '>\n'
        '<a class="skip-link" href="#main">' + SKIP[lang] + '</a>\n'
        + topline(lang) + '\n' + header(lang, page) + '\n' + main_html + '\n' + footer(lang, page) + '\n'
        + sc + '\n</body>\n</html>\n'
    )


VENDOR_SCRIPTS = ['assets/vendor/xlsx.full.min.js', 'assets/vendor/papaparse.min.js', 'assets/vendor/fflate.min.js']
TOOL_SCRIPTS = VENDOR_SCRIPTS + ['assets/i18n.js', 'assets/common.js']
BASE_SCRIPTS = ['assets/i18n.js', 'assets/common.js']


def tool_scripts(slug):
    return TOOL_SCRIPTS + ['assets/' + TOOL_BY_SLUG[slug]['js']]


# ── 도구 페이지 조각 ──────────────────────────────────────
def page_head(lang, tool):
    i = LANGS.index(lang)
    ti = tool['i18n'][lang]
    crumbs = '<p class="crumbs"><a href="' + LINK(lang, lang, 'index') + '">SheetFeather</a> › <span>' + A(tool['name'][i]) + '</span></p>'
    h1 = ti['title'].split(' | ')[0].split(' — ')[0]
    note = ('<p class="privacy-note">' + LOCK_SVG + T(lang, 'common.privacy_note') + '</p>')
    return ('<div class="page-head">\n    ' + crumbs + '\n'
            '    <h1>' + A(h1) + '</h1>\n'
            '    <p class="lead">' + A(ti['lead']) + '</p>\n    ' + note + '\n  </div>')


def drop_panel(lang, strong, hint, accept, multiple=False):
    file_aria = A(T(lang, 'common.file_input_aria', label=strong))
    return (
        '<div class="panel" id="drop-panel">\n'
        '  <div class="drop" id="drop" role="button" tabindex="0" aria-label="' + A(strong) + '">\n'
        '    <span class="ico" aria-hidden="true">' + DROP_SVG + '</span>\n'
        '    <strong>' + A(strong) + '</strong>\n'
        '    <span class="hint">' + A(hint) + '</span>\n'
        '    <span class="drop-pill" aria-hidden="true">' + T(lang, 'common.drop_pill') + '</span>\n'
        '    <span class="drop-note">' + LOCK_SVG + T(lang, 'common.drop_note') + '</span>\n'
        '    <input class="drop-input" id="file-input" type="file" accept="' + accept + '"' + (' multiple' if multiple else '') + ' aria-label="' + file_aria + '">\n'
        '  </div>\n</div>'
    )


def sample_bar(lang, note_key=None):
    note = T(lang, note_key) if note_key else T(lang, 'common.sample_note')
    return ('<div class="sample-bar">\n'
            '  <button class="btn btn-ghost btn-sm" id="sample-btn" type="button">' + T(lang, 'common.sample_btn') + '</button>\n'
            '  <span class="note">' + note + '</span>\n'
            '</div>')


def paste_panel(lang):
    return (
        '<div class="panel paste-panel" id="paste-panel">\n'
        '  <label class="field-label" for="paste-area">' + T(lang, 'common.paste_label') + '</label>\n'
        '  <textarea class="textarea" id="paste-area" rows="4" spellcheck="false" placeholder="' + A(T(lang, 'common.paste_ph')) + '"></textarea>\n'
        '  <div class="btn-row paste-actions">\n'
        '    <button class="btn btn-primary btn-sm" id="paste-load" type="button">' + T(lang, 'common.paste_load') + '</button>\n'
        '    <button class="btn btn-ghost btn-sm" id="sample-btn" type="button">' + T(lang, 'common.sample_btn') + '</button>\n'
        '  </div>\n'
        '  <p class="note">' + T(lang, 'common.paste_note') + '</p>\n'
        '</div>'
    )


def editor_head():
    return (
        '<div class="editor-head"><div class="file-row"><span class="file-ico" aria-hidden="true">' + FILE_SVG + '</span>'
        '<div class="file-meta"><div class="file-name" id="file-name">-</div><div class="file-sub" id="file-meta">-</div></div></div>'
        '<span class="editor-meta" id="editor-meta">-</span></div>'
    )


def sheet_field(lang):
    return ('<div class="field" id="sheet-field" hidden><label class="field-label" for="sheet-select">' + T(lang, 'common.sheet_select') + '</label>'
            '<select class="select" id="sheet-select"><option>' + T(lang, 'common.sheet_placeholder') + '</option></select></div>\n'
            '        <dl class="info-grid" id="info-grid"></dl>\n')


def preview_block(lang, cap_id='preview-cap'):
    return ('<div class="grid-scroll" id="preview" role="region" aria-label="' + A(T(lang, 'common.preview_aria')) + '" tabindex="0"></div>\n'
            '      <p class="grid-cap" id="' + cap_id + '"></p>')


def result_panel_std(lang, extra=''):
    return (
        '<section class="panel" id="result-panel" hidden>\n'
        '  <h2>' + T(lang, 'common.result_h') + '</h2>\n'
        '  <div class="file-row">\n'
        '    <div class="file-meta"><div class="file-name" id="result-name">-</div><div class="file-sub" id="result-sub">-</div></div>\n'
        '    <button class="btn btn-ghost btn-sm" id="result-dl" type="button">' + T(lang, 'common.redownload') + '</button>\n'
        '  </div>\n'
        '  <div class="result-stats" id="result-stats"></div>\n'
        + extra +
        '  <p class="note" id="result-note"></p>\n'
        '</section>'
    )


def steps_section(lang, tool):
    ti = tool['i18n'][lang]
    li = ''.join('<li>' + A(s) + '</li>' for s in ti['steps'])
    return '<section class="section steps">\n<h2>' + T(lang, 'common.steps_h') + '</h2>\n<ol>' + li + '</ol>\n</section>'


def faq_section(lang, tool):
    i = LANGS.index(lang)
    ti = tool['i18n'][lang]
    parts = []
    for k, (q, a) in enumerate(ti['faq']):
        op = ' open' if k == 0 else ''
        parts.append('<details' + op + '><summary>' + A(q) + '</summary><p>' + A(a) + '</p></details>')
    return '<section class="section">\n<h2>' + T(lang, 'common.faq_h', name=A(tool['name'][i])) + '</h2>\n<div class="faq">\n' + '\n'.join(parts) + '\n</div>\n</section>'


def related_section(lang, tool):
    i = LANGS.index(lang)
    cards = []
    for slug in tool['related']:
        t = TOOL_BY_SLUG[slug]
        cards.append('<a class="combo-card" href="' + slug + '.html"><strong>' + A(t['name'][i]) + '</strong>'
                     '<span>' + A(t['short'][i]) + '</span><span class="combo-go">' + T(lang, 'common.related_go') + '</span></a>')
    return ('<section class="home-sec">\n    <div class="sec-head"><h2>' + T(lang, 'common.related_h') + '</h2></div>\n'
            '    <div class="combo-grid">' + ''.join(cards) + '</div>\n  </section>')


def tool_page(lang, slug, side_html, stack_html):
    t = TOOL_BY_SLUG[slug]
    i = LANGS.index(lang)
    ti = t['i18n'][lang]
    main = (
        '<main id="main" class="wrap">\n  ' + page_head(lang, t) + '\n'
        '  <div class="tool-layout">\n    <aside class="side">\n' + side_html + '\n    </aside>\n'
        '    <section class="stack">\n' + stack_html + '\n    </section>\n  </div>\n'
        + steps_section(lang, t) + '\n' + faq_section(lang, t) + '\n' + related_section(lang, t) + '\n' + sister_banner(lang) + '\n</main>'
    )
    lds = [
        app_ld(lang, t), faq_ld(ti['faq']),
        crumbs_ld(lang, [('SheetFeather', 'index'), (t['name'][i], slug + '.html')]),
    ]
    return page_html(lang, slug + '.html', ti['title'], ti['desc'], lds, main, tool_scripts(slug), keywords=ti['keywords'])


# ── 각 도구 페이지 ────────────────────────────────────────
def build_csv_excel(lang):
    t = TOOL_BY_SLUG['csv-excel']
    ti = t['i18n'][lang]
    side = '''<div class="panel">
  <h2>''' + T(lang, 'ce.h2') + '''</h2>
  <div class="field"><div class="summary" id="dir-summary">''' + T(lang, 'ce.dir_summary') + '''</div></div>
  <div class="field"><label class="field-label" for="delim">''' + T(lang, 'ce.delim_label') + '''</label>
    <select class="select" id="delim">
      <option value="auto" selected>''' + T(lang, 'ce.delim_auto') + '''</option>
      <option value=",">''' + T(lang, 'ce.delim_comma') + '''</option>
      <option value=";">''' + T(lang, 'ce.delim_semi') + '''</option>
      <option value="&#9;">''' + T(lang, 'ce.delim_tab') + '''</option>
      <option value="|">''' + T(lang, 'ce.delim_pipe') + '''</option>
    </select>
    <p class="note">''' + T(lang, 'ce.delim_note') + '''</p>
  </div>
  <div class="field"><label class="field-label" for="src-encoding">''' + T(lang, 'ce.src_enc_label') + '''</label>
    <select class="select" id="src-encoding">
      <option value="auto" selected>''' + T(lang, 'ce.src_enc_auto') + '''</option>
      <option value="utf-8">UTF-8</option>
      <option value="euc-kr">EUC-KR (CP949)</option>
      <option value="shift_jis">Shift-JIS</option>
      <option value="utf-16le">UTF-16 LE</option>
      <option value="utf-16be">UTF-16 BE</option>
    </select>
  </div>
  <div class="field"><label class="field-label" for="sheet-select">''' + T(lang, 'ce.sheet_select_label') + '''</label>
    <select class="select" id="sheet-select" disabled><option>''' + T(lang, 'common.sheet_placeholder') + '''</option></select>
  </div>
  <div class="field"><label class="field-label" for="sheet-name">''' + T(lang, 'ce.sheet_name_label') + '''</label>
    <input class="input" id="sheet-name" type="text" maxlength="31" placeholder="''' + A(T(lang, 'ce.sheet_name_ph')) + '''" disabled>
  </div>
  <div class="field"><label class="check"><input type="checkbox" id="csv-bom" checked disabled><span>''' + T(lang, 'ce.bom') + '''<small>''' + T(lang, 'ce.bom_small') + '''</small></span></label></div>
  <div class="field"><label class="check"><input type="checkbox" id="protect-num" checked><span>''' + T(lang, 'ce.protect') + '''<small>''' + T(lang, 'ce.protect_small') + '''</small></span></label></div>
  <div class="field"><label class="check"><input type="checkbox" id="csv-safe"><span>''' + T(lang, 'common.csv_safe') + '''<small>''' + T(lang, 'common.csv_safe_small') + '''</small></span></label></div>
  <div class="field"><button class="btn btn-primary btn-block" id="run-btn" type="button" disabled>''' + T(lang, 'ce.run') + '''</button></div>
  <p class="note format-note" id="format-note">''' + T(lang, 'ce.format_note') + '''</p>
</div>'''
    stack = (
        drop_panel(lang, ti['dropStrong'], ti['dropHint'], ACCEPT_TABLE) + '\n'
        + paste_panel(lang) + '\n'
        '<p class="status" id="status" role="status" aria-live="polite"></p>\n'
        '<section class="panel" id="editor-panel" hidden>\n  ' + editor_head() + '\n'
        '  <dl class="info-grid" id="info-grid"></dl>\n  ' + preview_block(lang) + '\n</section>\n'
        + result_panel_std(lang)
    )
    return tool_page(lang, 'csv-excel', side, stack)


def build_to_json_md(lang):
    t = TOOL_BY_SLUG['to-json-md']
    ti = t['i18n'][lang]
    side = '''<div class="panel">
  <h2>''' + T(lang, 'jm.h2') + '''</h2>
  <div class="field"><span class="field-label">''' + T(lang, 'jm.out_format') + '''</span>
    <div class="chips chips-2"><button type="button" class="chip" id="fmt-json" aria-pressed="true">''' + T(lang, 'jm.fmt_json') + '''</button><button type="button" class="chip" id="fmt-md" aria-pressed="false">''' + T(lang, 'jm.fmt_md') + '''</button><button type="button" class="chip" id="fmt-html" aria-pressed="false">''' + T(lang, 'jm.fmt_html') + '''</button><button type="button" class="chip" id="fmt-sql" aria-pressed="false">''' + T(lang, 'jm.fmt_sql') + '''</button></div>
  </div>
  <div class="field" id="sheet-field" hidden><label class="field-label" for="sheet-select">''' + T(lang, 'jm.sheet_select_label') + '''</label>
    <select class="select" id="sheet-select"><option>''' + T(lang, 'common.sheet_placeholder') + '''</option></select>
  </div>
  <div class="field"><label class="check"><input type="checkbox" id="use-header" checked><span>''' + T(lang, 'jm.use_header') + '''<small>''' + T(lang, 'jm.use_header_small') + '''</small></span></label></div>
  <div class="field">
    <div id="json-opts">
      <label class="check"><input type="checkbox" id="pretty" checked><span>''' + T(lang, 'jm.pretty') + '''</span></label>
      <label class="check"><input type="checkbox" id="jsonl"><span>''' + T(lang, 'jm.jsonl') + '''</span></label>
    </div>
  </div>
  <div class="field" id="sql-opts" hidden><label class="field-label" for="sql-table">''' + T(lang, 'jm.sql_table_label') + '''</label>
    <input class="input" id="sql-table" type="text" value="my_table" maxlength="64" spellcheck="false" autocomplete="off" placeholder="''' + A(T(lang, 'jm.sql_table_ph')) + '''">
  </div>
  <div class="field"><button class="btn btn-primary btn-block" id="run-btn" type="button" disabled>''' + T(lang, 'jm.run') + '''</button></div>
  <p class="note format-note" id="format-note"></p>
</div>'''
    stack = (
        drop_panel(lang, ti['dropStrong'], ti['dropHint'], ACCEPT_TABLE) + '\n'
        + paste_panel(lang) + '\n'
        '<p class="status" id="status" role="status" aria-live="polite"></p>\n'
        '<section class="panel" id="editor-panel" hidden>\n  ' + editor_head() + '\n'
        '  <dl class="info-grid" id="info-grid"></dl>\n  ' + preview_block(lang) + '\n</section>\n'
        + result_panel_std(
            lang,
            '  <div class="btn-row" style="margin-top:10px"><button class="btn btn-ghost btn-sm" id="copy-btn" type="button">' + T(lang, 'common.copy_btn') + '</button></div>\n'
            '  <pre class="code-out" id="code-out" tabindex="0" aria-label="' + A(T(lang, 'common.result_code_aria')) + '"></pre>\n'
        )
    )
    return tool_page(lang, 'to-json-md', side, stack)


def build_encoding_fix(lang):
    t = TOOL_BY_SLUG['encoding-fix']
    ti = t['i18n'][lang]
    side = '''<div class="panel">
  <h2>''' + T(lang, 'ef.h2') + '''</h2>
  <div class="field"><label class="field-label" for="src-enc">''' + T(lang, 'ef.src_label') + '''</label>
    <select class="select" id="src-enc">
      <option value="auto" selected>''' + T(lang, 'ef.src_auto') + '''</option>
      <option value="utf-8">UTF-8</option>
      <option value="euc-kr">EUC-KR (CP949)</option>
      <option value="shift_jis">Shift-JIS</option>
      <option value="utf-16le">UTF-16 LE</option>
      <option value="utf-16be">UTF-16 BE</option>
    </select>
    <p class="note">''' + T(lang, 'ef.src_note') + '''</p>
  </div>
  <div class="field"><label class="field-label" for="dst-enc">''' + T(lang, 'ef.dst_label') + '''</label>
    <select class="select" id="dst-enc">
      <option value="utf-8-bom" selected>''' + T(lang, 'ef.dst_utf8bom') + '''</option>
      <option value="utf-8">''' + T(lang, 'ef.dst_utf8') + '''</option>
      <option value="euc-kr">EUC-KR (CP949)</option>
      <option value="shift_jis">Shift-JIS</option>
      <option value="utf-16le">UTF-16 LE</option>
    </select>
  </div>
  <div class="field"><label class="field-label" for="delim">''' + T(lang, 'ef.delim_label') + '''</label>
    <select class="select" id="delim">
      <option value="auto" selected>''' + T(lang, 'ef.delim_auto') + '''</option>
      <option value=",">''' + T(lang, 'ef.delim_comma') + '''</option>
      <option value=";">''' + T(lang, 'ef.delim_semi') + '''</option>
      <option value="&#9;">''' + T(lang, 'ef.delim_tab') + '''</option>
      <option value="|">''' + T(lang, 'ef.delim_pipe') + '''</option>
    </select>
  </div>
  <div class="field"><button class="btn btn-primary btn-block" id="run-btn" type="button" disabled>''' + T(lang, 'ef.run') + '''</button></div>
  <p class="note format-note" id="format-note">''' + T(lang, 'ef.format_note') + '''</p>
</div>'''
    stack = (
        drop_panel(lang, ti['dropStrong'], ti['dropHint'], '.csv,.tsv,.txt') + '\n'
        + sample_bar(lang, 'ef.sample_note') + '\n'
        '<p class="status" id="status" role="status" aria-live="polite"></p>\n'
        '<section class="panel" id="editor-panel" hidden>\n  ' + editor_head() + '\n'
        '  <dl class="info-grid" id="info-grid"></dl>\n  ' + preview_block(lang) + '\n</section>\n'
        + result_panel_std(lang)
    )
    return tool_page(lang, 'encoding-fix', side, stack)


def build_merge(lang):
    t = TOOL_BY_SLUG['merge']
    ti = t['i18n'][lang]
    side = '''<div class="panel">
  <h2>''' + T(lang, 'mg.h2') + '''</h2>
  <div class="field"><span class="field-label">''' + T(lang, 'mg.mode_label') + '''</span>
    <div class="chips chips-2"><button type="button" class="chip" id="mode-append" aria-pressed="true">''' + T(lang, 'mg.mode_append') + '''</button><button type="button" class="chip" id="mode-sheets" aria-pressed="false">''' + T(lang, 'mg.mode_sheets') + '''</button></div>
  </div>
  <div class="field" id="append-opts">
    <label class="check"><input type="checkbox" id="use-header" checked><span>''' + T(lang, 'mg.use_header') + '''<small>''' + T(lang, 'mg.use_header_small') + '''</small></span></label>
    <label class="check"><input type="checkbox" id="add-source"><span>''' + T(lang, 'mg.add_source') + '''</span></label>
    <label class="check"><input type="checkbox" id="skip-empty" checked><span>''' + T(lang, 'mg.skip_empty') + '''</span></label>
  </div>
  <div class="field" id="sheets-opts" hidden>
    <p class="note">''' + T(lang, 'mg.sheets_note') + '''</p>
  </div>
  <div class="field"><label class="field-label" for="out-format">''' + T(lang, 'mg.out_format_label') + '''</label>
    <select class="select" id="out-format"><option value="xlsx" selected>''' + T(lang, 'mg.out_xlsx') + '''</option><option value="csv">''' + T(lang, 'mg.out_csv') + '''</option></select>
    <label class="check" style="margin-top:8px"><input type="checkbox" id="csv-safe"><span>''' + T(lang, 'common.csv_safe') + '''<small>''' + T(lang, 'common.csv_safe_small') + '''</small></span></label>
  </div>
  <div class="field"><button class="btn btn-primary btn-block" id="run-btn" type="button" disabled>''' + T(lang, 'mg.run') + '''</button></div>
  <p class="note format-note" id="format-note"></p>
</div>'''
    stack = (
        drop_panel(lang, ti['dropStrong'], ti['dropHint'], ACCEPT_TABLE, multiple=True) + '\n'
        + sample_bar(lang, 'mg.sample_note') + '\n'
        '<p class="status" id="status" role="status" aria-live="polite"></p>\n'
        '<section class="panel" id="editor-panel" hidden>\n'
        '  <div class="list-head"><h2>' + T(lang, 'mg.list_h') + '</h2><span class="list-total" id="list-total">' + T(lang, 'mg.list_total') + '</span></div>\n'
        '  <div class="rows" id="file-list"></div>\n'
        '  <p class="note">' + T(lang, 'mg.list_note') + '</p>\n'
        '</section>\n'
        '<section class="panel" id="preview-panel" hidden>\n  <h2>' + T(lang, 'mg.preview_h') + '</h2>\n'
        '  <dl class="info-grid" id="info-grid"></dl>\n  ' + preview_block(lang) + '\n</section>\n'
        + result_panel_std(lang)
    )
    return tool_page(lang, 'merge', side, stack)


def build_split(lang):
    t = TOOL_BY_SLUG['split']
    ti = t['i18n'][lang]
    side = '''<div class="panel">
  <h2>''' + T(lang, 'sp.h2') + '''</h2>
  <div class="field"><span class="field-label">''' + T(lang, 'sp.mode_label') + '''</span>
    <div class="chips chips-2"><button type="button" class="chip" id="mode-rows" aria-pressed="true">''' + T(lang, 'sp.mode_rows') + '''</button><button type="button" class="chip" id="mode-col" aria-pressed="false">''' + T(lang, 'sp.mode_col') + '''</button></div>
  </div>
  <div class="field" id="rows-opts">
    <label class="field-label" for="rows-per">''' + T(lang, 'sp.rows_per_label') + '''</label>
    <input class="input" id="rows-per" type="number" min="1" step="1" value="1000" inputmode="numeric">
  </div>
  <div class="field" id="col-opts" hidden>
    <label class="field-label" for="split-col">''' + T(lang, 'sp.split_col_label') + '''</label>
    <select class="select" id="split-col"></select>
  </div>
  <div class="field"><div class="summary" id="rows-summary">-</div></div>
  <div class="field"><label class="field-label" for="out-format">''' + T(lang, 'sp.out_format_label') + '''</label>
    <select class="select" id="out-format">
      <option value="same" selected>''' + T(lang, 'sp.out_same') + '''</option>
      <option value="xlsx">''' + T(lang, 'sp.out_xlsx') + '''</option>
      <option value="csv">''' + T(lang, 'sp.out_csv') + '''</option>
    </select>
    <label class="check" style="margin-top:8px"><input type="checkbox" id="csv-safe"><span>''' + T(lang, 'common.csv_safe') + '''<small>''' + T(lang, 'common.csv_safe_small') + '''</small></span></label>
  </div>
  <div class="field"><label class="check"><input type="checkbox" id="keep-header" checked><span>''' + T(lang, 'sp.keep_header') + '''<small>''' + T(lang, 'sp.keep_header_small') + '''</small></span></label></div>
  <div class="field"><button class="btn btn-primary btn-block" id="run-btn" type="button" disabled>''' + T(lang, 'sp.run') + '''</button></div>
  <p class="note format-note" id="format-note"></p>
</div>'''
    stack = (
        drop_panel(lang, ti['dropStrong'], ti['dropHint'], ACCEPT_TABLE) + '\n'
        + sample_bar(lang, 'sp.sample_note') + '\n'
        '<p class="status" id="status" role="status" aria-live="polite"></p>\n'
        '<section class="panel" id="editor-panel" hidden>\n  ' + editor_head() + '\n'
        '  <div class="field" id="sheet-field" hidden><label class="field-label" for="sheet-select">' + T(lang, 'common.sheet_select') + '</label>'
        '<select class="select" id="sheet-select"><option>' + T(lang, 'common.sheet_placeholder') + '</option></select></div>\n'
        '  <dl class="info-grid" id="info-grid"></dl>\n  ' + preview_block(lang) + '\n</section>\n'
        + result_panel_std(lang, '  <h3>' + T(lang, 'sp.result_list_h') + '</h3>\n  <div class="file-chips" id="file-summary"></div>\n')
    )
    return tool_page(lang, 'split', side, stack)


def build_dedupe(lang):
    t = TOOL_BY_SLUG['dedupe']
    ti = t['i18n'][lang]
    side = '''<div class="panel">
  <h2>''' + T(lang, 'dd.h2') + '''</h2>
  <div class="field"><label class="field-label" for="key-mode">''' + T(lang, 'dd.key_mode_label') + '''</label>
    <select class="select" id="key-mode"><option value="all" selected>''' + T(lang, 'dd.key_all') + '''</option><option value="cols">''' + T(lang, 'dd.key_cols') + '''</option></select>
  </div>
  <div class="field" id="key-cols-wrap" hidden><span class="field-label">''' + T(lang, 'dd.key_cols_label') + '''</span><div class="key-cols" id="key-cols"></div></div>
  <div class="field"><label class="field-label" for="keep">''' + T(lang, 'dd.keep_label') + '''</label>
    <select class="select" id="keep"><option value="first" selected>''' + T(lang, 'dd.keep_first') + '''</option><option value="last">''' + T(lang, 'dd.keep_last') + '''</option></select>
  </div>
  <div class="field">
    <label class="check"><input type="checkbox" id="use-header" checked><span>''' + T(lang, 'dd.use_header') + '''</span></label>
    <label class="check"><input type="checkbox" id="trim" checked><span>''' + T(lang, 'dd.trim') + '''<small>''' + T(lang, 'dd.trim_small') + '''</small></span></label>
    <label class="check"><input type="checkbox" id="ignore-case"><span>''' + T(lang, 'dd.ignore_case') + '''</span></label>
    <label class="check"><input type="checkbox" id="remove-empty-rows" checked><span>''' + T(lang, 'dd.rm_empty_rows') + '''</span></label>
    <label class="check"><input type="checkbox" id="remove-empty-cols" checked><span>''' + T(lang, 'dd.rm_empty_cols') + '''</span></label>
  </div>
  <div class="field"><label class="field-label" for="out-format">''' + T(lang, 'dd.out_format_label') + '''</label>
    <select class="select" id="out-format"><option value="xlsx" selected>''' + T(lang, 'dd.out_xlsx') + '''</option><option value="csv">''' + T(lang, 'dd.out_csv') + '''</option></select>
    <label class="check" style="margin-top:8px"><input type="checkbox" id="csv-safe"><span>''' + T(lang, 'common.csv_safe') + '''<small>''' + T(lang, 'common.csv_safe_small') + '''</small></span></label>
  </div>
  <div class="field"><button class="btn btn-primary btn-block" id="run-btn" type="button" disabled>''' + T(lang, 'dd.run') + '''</button></div>
  <p class="note format-note" id="format-note">''' + T(lang, 'dd.format_note') + '''</p>
</div>'''
    stack = (
        drop_panel(lang, ti['dropStrong'], ti['dropHint'], ACCEPT_TABLE) + '\n'
        + paste_panel(lang) + '\n'
        '<p class="status" id="status" role="status" aria-live="polite"></p>\n'
        '<section class="panel" id="editor-panel" hidden>\n  ' + editor_head() + '\n'
        '  <div class="field" id="sheet-field" hidden><label class="field-label" for="sheet-select">' + T(lang, 'common.sheet_select') + '</label>'
        '<select class="select" id="sheet-select"><option>' + T(lang, 'common.sheet_placeholder') + '</option></select></div>\n'
        '  <dl class="info-grid" id="info-grid"></dl>\n  ' + preview_block(lang) + '\n</section>\n'
        + result_panel_std(
            lang,
            '  <h3>' + T(lang, 'dd.result_h') + '</h3>\n  <div class="grid-scroll" id="result-preview" tabindex="0"></div>\n'
            '  <p class="grid-cap" id="result-cap"></p>\n'
        )
    )
    return tool_page(lang, 'dedupe', side, stack)


def build_masking(lang):
    t = TOOL_BY_SLUG['masking']
    ti = t['i18n'][lang]
    side = '''<div class="panel">
  <h2>''' + T(lang, 'mk.h2') + '''</h2>
  <div class="field"><label class="field-label" for="mask-style">''' + T(lang, 'mk.style_label') + '''</label>
    <select class="select" id="mask-style">
      <option value="partial" selected>''' + T(lang, 'mk.style_partial') + '''</option>
      <option value="stars">''' + T(lang, 'mk.style_stars') + '''</option>
    </select>
  </div>
  <div class="field"><span class="field-label">''' + T(lang, 'mk.patterns_label') + '''</span>
    <label class="check"><input type="checkbox" id="p-name" checked><span>''' + T(lang, 'mk.p_name') + '''</span></label>
    <label class="check"><input type="checkbox" id="p-phone" checked><span>''' + T(lang, 'mk.p_phone') + '''</span></label>
    <label class="check"><input type="checkbox" id="p-email" checked><span>''' + T(lang, 'mk.p_email') + '''</span></label>
    <label class="check"><input type="checkbox" id="p-rrn" checked><span>''' + T(lang, 'mk.p_rrn') + '''</span></label>
    <label class="check"><input type="checkbox" id="p-biz" checked><span>''' + T(lang, 'mk.p_biz') + '''</span></label>
    <label class="check"><input type="checkbox" id="p-account" checked><span>''' + T(lang, 'mk.p_account') + '''</span></label>
    <label class="check"><input type="checkbox" id="p-card" checked><span>''' + T(lang, 'mk.p_card') + '''</span></label>
  </div>
  <div class="field"><button class="btn btn-primary btn-block" id="run-btn" type="button" disabled>''' + T(lang, 'mk.run') + '''</button></div>
  <p class="note format-note" id="format-note">''' + T(lang, 'mk.format_note') + '''</p>
</div>'''
    stack = (
        drop_panel(lang, ti['dropStrong'], ti['dropHint'], ACCEPT_TABLE) + '\n'
        + paste_panel(lang) + '\n'
        '<p class="status" id="status" role="status" aria-live="polite"></p>\n'
        '<section class="panel" id="editor-panel" hidden>\n  ' + editor_head() + '\n'
        '  <div class="field" id="sheet-field" hidden><label class="field-label" for="sheet-select">' + T(lang, 'common.sheet_select') + '</label>'
        '<select class="select" id="sheet-select"><option>' + T(lang, 'common.sheet_placeholder') + '</option></select></div>\n'
        '  <dl class="info-grid" id="info-grid"></dl>\n'
        '  <h3>' + T(lang, 'mk.col_config_h') + '</h3>\n  <div class="col-config" id="col-config"></div>\n'
        '  <h3>' + T(lang, 'mk.preview_h') + '</h3>\n  ' + preview_block(lang) + '\n</section>\n'
        + result_panel_std(
            lang,
            '  <div class="stat-cards" id="result-cards"></div>\n'
            '  <h3>' + T(lang, 'mk.result_h') + '</h3>\n  <div class="grid-scroll" id="result-preview" tabindex="0"></div>\n'
            '  <p class="grid-cap" id="result-cap"></p>\n'
        )
    )
    return tool_page(lang, 'masking', side, stack)


def build_diff(lang):
    t = TOOL_BY_SLUG['diff']
    ti = t['i18n'][lang]
    side = '''<div class="panel">
  <h2>''' + T(lang, 'df.h2') + '''</h2>
  <div class="field"><label class="check"><input type="checkbox" id="use-header" checked><span>''' + T(lang, 'df.use_header') + '''<small>''' + T(lang, 'df.use_header_small') + '''</small></span></label></div>
  <div class="field"><label class="field-label" for="key-mode">''' + T(lang, 'df.key_mode_label') + '''</label>
    <select class="select" id="key-mode">
      <option value="col" selected>''' + T(lang, 'df.key_col') + '''</option>
      <option value="index">''' + T(lang, 'df.key_index') + '''</option>
    </select>
  </div>
  <div class="field" id="key-col-wrap"><label class="field-label" for="key-col">''' + T(lang, 'df.key_col_label') + '''</label>
    <select class="select" id="key-col"><option>''' + T(lang, 'df.key_col_ph') + '''</option></select>
    <p class="note">''' + T(lang, 'df.key_note') + '''</p>
  </div>
  <div class="field"><button class="btn btn-primary btn-block" id="run-btn" type="button" disabled>''' + T(lang, 'df.run') + '''</button></div>
  <p class="note format-note" id="format-note">''' + T(lang, 'df.format_note') + '''</p>
</div>'''

    def drop2(drop_id, input_id, strong, hint):
        file_aria = A(T(lang, 'common.file_input_aria', label=strong))
        return ('    <div class="drop drop-compact" id="' + drop_id + '" role="button" tabindex="0" aria-label="' + A(strong) + '">\n'
                '      <span class="ico" aria-hidden="true">' + DROP_SVG + '</span>\n'
                '      <strong>' + A(strong) + '</strong>\n'
                '      <span class="hint">' + A(hint) + '</span>\n'
                '      <span class="drop-pill" aria-hidden="true">' + T(lang, 'common.drop_pill') + '</span>\n'
                '      <input class="drop-input" id="' + input_id + '" type="file" accept="' + ACCEPT_TABLE + '" aria-label="' + file_aria + '">\n'
                '    </div>')

    drops = ('<div class="panel" id="drop-panel">\n  <div class="two-drops">\n'
             + drop2('drop-a', 'file-a', T(lang, 'df.drop_a'), T(lang, 'df.drop_hint')) + '\n'
             + drop2('drop-b', 'file-b', T(lang, 'df.drop_b'), T(lang, 'df.drop_hint')) + '\n'
             '  </div>\n</div>')

    def file_head(pre):
        return ('<div class="editor-head"><div class="file-row"><span class="file-ico" aria-hidden="true">' + FILE_SVG + '</span>'
                '<div class="file-meta"><div class="file-name" id="file-' + pre + '-name">-</div><div class="file-sub" id="file-' + pre + '-meta">-</div></div></div>'
                '<div id="sheet-' + pre + '-field" hidden><select class="select" id="sheet-' + pre + '" aria-label="' + A(T(lang, 'df.sheet_a_aria' if pre == 'a' else 'df.sheet_b_aria')) + '"></select></div></div>')

    stack = (
        drops + '\n' + sample_bar(lang, 'df.sample_note') + '\n'
        '<p class="status" id="status" role="status" aria-live="polite"></p>\n'
        '<section class="panel" id="editor-panel" hidden>\n'
        '  <h2>' + T(lang, 'df.files_h') + '</h2>\n  ' + file_head('a') + '\n  ' + file_head('b') + '\n'
        '  <dl class="info-grid" id="info-grid"></dl>\n</section>\n'
        '<section class="panel" id="result-panel" hidden>\n'
        '  <h2>' + T(lang, 'df.result_h') + '</h2>\n'
        '  <div class="file-row"><div class="file-meta"><div class="file-name" id="result-name">-</div><div class="file-sub" id="result-sub">-</div></div>'
        '<button class="btn btn-ghost btn-sm" id="result-dl" type="button">' + T(lang, 'common.redownload') + '</button></div>\n'
        '  <div class="stat-cards" id="diff-cards"></div>\n'
        '  <div class="result-stats" id="result-stats"></div>\n'
        '  <div class="legend"><span><i class="lg-add"></i>' + T(lang, 'df.legend_add') + '</span><span><i class="lg-del"></i>' + T(lang, 'df.legend_del') + '</span>'
        '<span><i class="lg-mod"></i>' + T(lang, 'df.legend_mod') + '</span><span><i></i>' + T(lang, 'df.legend_same') + '</span></div>\n'
        '  <div class="grid-scroll" id="result-preview" tabindex="0" hidden></div>\n'
        '  <p class="grid-cap" id="result-cap"></p>\n'
        '  <div id="mod-wrap" hidden><h3>' + T(lang, 'df.mod_h') + '</h3><div class="file-chips" id="mod-list"></div></div>\n'
        '  <p class="note" id="result-note"></p>\n'
        '</section>'
    )
    return tool_page(lang, 'diff', side, stack)


def build_editor(lang):
    t = TOOL_BY_SLUG['editor']
    ti = t['i18n'][lang]
    side = '''<div class="panel">
  <h2>''' + T(lang, 'ed.h2') + '''</h2>
  <div class="field"><label class="check"><input type="checkbox" id="use-header" checked><span>''' + T(lang, 'ed.use_header') + '''<small>''' + T(lang, 'ed.use_header_small') + '''</small></span></label></div>
  <div class="field"><label class="field-label" for="search-input">''' + T(lang, 'ed.search_label') + '''</label>
    <input class="input" id="search-input" type="search" autocomplete="off" placeholder="''' + A(T(lang, 'ed.search_ph')) + '''">
    <p class="note" id="search-count"></p>
  </div>
  <div class="field"><span class="field-label">''' + T(lang, 'ed.find_label') + '''</span>
    <div class="field"><input class="input" id="find-text" type="text" autocomplete="off" spellcheck="false" placeholder="''' + A(T(lang, 'ed.find_ph')) + '''" aria-label="''' + A(T(lang, 'ed.find_ph')) + '''"></div>
    <div class="field"><input class="input" id="replace-text" type="text" autocomplete="off" spellcheck="false" placeholder="''' + A(T(lang, 'ed.replace_ph')) + '''" aria-label="''' + A(T(lang, 'ed.replace_ph')) + '''"></div>
    <label class="check"><input type="checkbox" id="case-sensitive"><span>''' + T(lang, 'ed.case_opt') + '''<small>''' + T(lang, 'ed.case_note') + '''</small></span></label>
    <button class="btn btn-ghost btn-sm btn-block" id="replace-all-btn" type="button">''' + T(lang, 'ed.replace_btn') + '''</button>
  </div>
  <div class="field"><button class="btn btn-ghost btn-block" id="transpose-btn" type="button">''' + T(lang, 'ed.transpose_btn') + '''</button></div>
  <div class="field"><button class="btn btn-ghost btn-block" id="delete-cols-btn" type="button">''' + T(lang, 'ed.delete_cols_btn') + '''</button>
    <p class="note">''' + T(lang, 'ed.delete_cols_note') + '''</p>
  </div>
  <div class="field"><span class="field-label">''' + T(lang, 'ed.cols_show_h') + '''</span>
    <button class="btn btn-ghost btn-block" id="hide-cols-btn" type="button">''' + T(lang, 'ed.hide_cols_btn') + '''</button>
    <button class="btn btn-ghost btn-block" id="show-cols-btn" type="button" disabled>''' + T(lang, 'ed.show_cols_btn') + '''</button>
    <p class="note">''' + T(lang, 'ed.hidden_note') + '''</p>
  </div>
  <div class="field"><span class="field-label">''' + T(lang, 'ed.save_h') + '''</span>
    <button class="btn btn-primary btn-block" id="save-xlsx" type="button" disabled>''' + T(lang, 'ed.save_xlsx') + '''</button>
    <button class="btn btn-ghost btn-block" id="save-all-xlsx" type="button" disabled>''' + T(lang, 'ed.save_all_xlsx') + '''</button>
    <p class="note">''' + T(lang, 'ed.save_all_note') + '''</p>
    <button class="btn btn-ghost btn-block" id="save-csv" type="button" disabled>''' + T(lang, 'ed.save_csv') + '''</button>
    <label class="check" style="margin-top:8px"><input type="checkbox" id="csv-safe"><span>''' + T(lang, 'common.csv_safe') + '''<small>''' + T(lang, 'common.csv_safe_small') + '''</small></span></label>
    <p class="note ed-save-warn">''' + T(lang, 'ed.warn_short') + '''</p>
  </div>
  <div class="field"><button class="btn btn-ghost btn-sm btn-block" id="reset-btn" type="button" disabled>''' + T(lang, 'ed.reset_btn') + '''</button></div>
</div>'''
    stack = (
        '<div class="notice ed-warn" id="editor-warn" role="note">' + T(lang, 'ed.warn_banner') + '</div>\n'
        + drop_panel(lang, ti['dropStrong'], ti['dropHint'], ACCEPT_TABLE) + '\n'
        + paste_panel(lang) + '\n'
        '<p class="status" id="status" role="status" aria-live="polite"></p>\n'
        '<section class="panel" id="editor-panel" hidden>\n  ' + editor_head() + '\n'
        '  <div class="field ed-sheet-field" id="sheet-field" hidden><label class="field-label" for="sheet-select">' + T(lang, 'common.sheet_select') + '</label>\n'
        '    <select class="select" id="sheet-select"><option>' + T(lang, 'common.sheet_placeholder') + '</option></select></div>\n'
        '  <dl class="info-grid" id="info-grid"></dl>\n'
        '  <p class="note ed-hint">' + T(lang, 'ed.shortcut_note') + '</p>\n'
        '  <p class="note ed-hidden-info" id="hidden-info" role="status"></p>\n'
        '  <div class="ed-toolbar">\n'
        '    <div class="btn-row ed-actions">\n'
        '      <button class="btn btn-ghost btn-sm" id="undo-btn" type="button" disabled>' + T(lang, 'ed.undo_btn') + '</button>\n'
        '      <button class="btn btn-ghost btn-sm" id="redo-btn" type="button" disabled>' + T(lang, 'ed.redo_btn') + '</button>\n'
        '      <button class="btn btn-ghost btn-sm" id="add-row-btn" type="button">' + T(lang, 'ed.add_row_btn') + '</button>\n'
        '    </div>\n'
        '    <div class="btn-row ed-pager">\n'
        '      <button class="btn btn-ghost btn-sm" id="page-prev" type="button" disabled>' + T(lang, 'ed.page_prev') + '</button>\n'
        '      <span class="ed-page-info" id="page-info"></span>\n'
        '      <button class="btn btn-ghost btn-sm" id="page-next" type="button" disabled>' + T(lang, 'ed.page_next') + '</button>\n'
        '    </div>\n'
        '  </div>\n'
        '  <div class="grid-scroll ed-scroll" id="editor-grid" role="region" aria-label="' + A(T(lang, 'ed.grid_aria')) + '" tabindex="0"></div>\n'
        '  <p class="grid-cap" id="editor-cap">' + T(lang, 'ed.cap_empty') + '</p>\n'
        '</section>\n'
        + result_panel_std(lang)
    )
    return tool_page(lang, 'editor', side, stack)


def build_vlookup(lang):
    t = TOOL_BY_SLUG['vlookup']
    ti = t['i18n'][lang]
    side = '''<div class="panel">
  <h2>''' + T(lang, 'vl.h2') + '''</h2>
  <div class="field"><label class="check"><input type="checkbox" id="use-header" checked><span>''' + T(lang, 'vl.use_header') + '''<small>''' + T(lang, 'vl.use_header_small') + '''</small></span></label></div>
  <div class="field"><label class="field-label" for="key-a">''' + T(lang, 'vl.key_a') + '''</label>
    <select class="select" id="key-a" disabled><option>''' + T(lang, 'vl.key_wait') + '''</option></select></div>
  <div class="field"><label class="field-label" for="key-b">''' + T(lang, 'vl.key_b') + '''</label>
    <select class="select" id="key-b" disabled><option>''' + T(lang, 'vl.key_wait') + '''</option></select></div>
  <div class="field"><span class="field-label">''' + T(lang, 'vl.join_label') + '''</span>
    <div class="chips chips-2"><button type="button" class="chip" id="join-left" aria-pressed="true">''' + T(lang, 'vl.join_left') + '''</button><button type="button" class="chip" id="join-inner" aria-pressed="false">''' + T(lang, 'vl.join_inner') + '''</button></div>
    <p class="note" id="join-note">''' + T(lang, 'vl.join_left_note') + '''</p>
  </div>
  <div class="field"><span class="field-label">''' + T(lang, 'vl.pull_label') + '''</span>
    <div class="key-cols" id="pull-cols"></div>
    <div class="btn-row" style="margin-top:6px"><button class="btn btn-ghost btn-sm" id="pull-all" type="button">''' + T(lang, 'vl.pull_all') + '''</button><button class="btn btn-ghost btn-sm" id="pull-none" type="button">''' + T(lang, 'vl.pull_none') + '''</button></div>
    <p class="note">''' + T(lang, 'vl.pull_note') + '''</p>
  </div>
  <div class="field"><label class="field-label" for="out-format">''' + T(lang, 'vl.out_format_label') + '''</label>
    <select class="select" id="out-format"><option value="xlsx" selected>''' + T(lang, 'vl.out_xlsx') + '''</option><option value="csv">''' + T(lang, 'vl.out_csv') + '''</option></select>
  </div>
  <div class="field"><label class="check"><input type="checkbox" id="csv-safe"><span>''' + T(lang, 'common.csv_safe') + '''<small>''' + T(lang, 'common.csv_safe_small') + '''</small></span></label></div>
  <div class="field"><button class="btn btn-primary btn-block" id="run-btn" type="button" disabled>''' + T(lang, 'vl.run') + '''</button></div>
  <p class="note format-note" id="format-note">''' + T(lang, 'vl.format_note') + '''</p>
</div>'''

    def drop2(drop_id, input_id, strong, title):
        lbl = A(T(lang, 'common.file_input_aria', label=strong))
        return ('    <div class="drop drop-compact" id="' + drop_id + '" role="button" tabindex="0" aria-label="' + A(strong) + '">\n'
                '      <span class="ico" aria-hidden="true">' + DROP_SVG + '</span>\n'
                '      <span class="drop-kicker"><b>' + A(title) + '</b></span>\n'
                '      <strong>' + A(strong) + '</strong>\n'
                '      <span class="hint">' + T(lang, 'vl.drop_hint') + '</span>\n'
                '      <span class="drop-pill" aria-hidden="true">' + T(lang, 'common.drop_pill') + '</span>\n'
                '      <span class="drop-note">' + LOCK_SVG + T(lang, 'common.drop_note') + '</span>\n'
                '      <input class="drop-input" id="' + input_id + '" type="file" accept="' + ACCEPT_TABLE + '" aria-label="' + lbl + '">\n'
                '    </div>')

    drops = ('<div class="panel" id="drop-panel">\n  <div class="two-drops">\n'
             + drop2('drop-a', 'file-a', T(lang, 'vl.drop_a'), T(lang, 'vl.table_a')) + '\n'
             + drop2('drop-b', 'file-b', T(lang, 'vl.drop_b'), T(lang, 'vl.table_b')) + '\n'
             '  </div>\n</div>')
    pastes = ('<div class="two-drops paste-drops">\n'
              '  <div class="panel paste-panel"><label class="field-label" for="paste-a">' + T(lang, 'vl.paste_a_label') + '</label>\n'
              '    <textarea class="textarea" id="paste-a" rows="3" spellcheck="false" placeholder="' + A(T(lang, 'vl.paste_ph')) + '"></textarea>\n'
              '    <div class="btn-row paste-actions"><button class="btn btn-primary btn-sm" id="paste-load-a" type="button">' + T(lang, 'vl.paste_btn') + '</button></div>\n'
              '  </div>\n'
              '  <div class="panel paste-panel"><label class="field-label" for="paste-b">' + T(lang, 'vl.paste_b_label') + '</label>\n'
              '    <textarea class="textarea" id="paste-b" rows="3" spellcheck="false" placeholder="' + A(T(lang, 'vl.paste_ph')) + '"></textarea>\n'
              '    <div class="btn-row paste-actions"><button class="btn btn-primary btn-sm" id="paste-load-b" type="button">' + T(lang, 'vl.paste_btn') + '</button></div>\n'
              '  </div>\n'
              '</div>')
    sample = ('<div class="sample-bar"><button class="btn btn-ghost btn-sm" id="sample-btn" type="button">' + T(lang, 'common.sample_btn') + '</button>'
              '<span class="note">' + T(lang, 'vl.sample_note') + '</span></div>')

    def file_head(pre, aria_key):
        return ('<div class="editor-head"><div class="file-row"><span class="file-ico" aria-hidden="true">' + FILE_SVG + '</span>'
                '<div class="file-meta"><div class="file-name" id="file-' + pre + '-name">-</div><div class="file-sub" id="file-' + pre + '-meta">-</div></div></div>'
                '<div id="sheet-' + pre + '-field" hidden><select class="select" id="sheet-' + pre + '" aria-label="' + A(T(lang, aria_key)) + '"></select></div></div>')

    stack = (drops + '\n' + pastes + '\n' + sample + '\n'
             + '<p class="status" id="status" role="status" aria-live="polite"></p>\n'
             + '<section class="panel" id="editor-panel" hidden>\n  <h2>' + T(lang, 'vl.files_h') + '</h2>\n'
             + file_head('a', 'vl.sheet_a_aria') + '\n  ' + file_head('b', 'vl.sheet_b_aria') + '\n'
             + '  <dl class="info-grid" id="info-grid"></dl>\n</section>\n'
             + '<section class="panel" id="result-panel" hidden>\n  <h2>' + T(lang, 'common.result_h') + '</h2>\n'
             '  <div class="file-row"><div class="file-meta"><div class="file-name" id="result-name">-</div><div class="file-sub" id="result-sub">-</div></div>'
             '<button class="btn btn-ghost btn-sm" id="result-dl" type="button">' + T(lang, 'common.redownload') + '</button></div>\n'
             '  <div class="stat-cards" id="match-cards"></div>\n'
             '  <div class="result-stats" id="result-stats"></div>\n'
             '  <h3>' + T(lang, 'vl.preview_h') + '</h3>\n'
             '  <div class="grid-scroll" id="result-preview" role="region" aria-label="' + A(T(lang, 'common.preview_aria')) + '" tabindex="0"></div>\n'
             '  <p class="grid-cap" id="result-cap"></p>\n'
             '  <p class="note" id="result-note"></p>\n'
             '</section>')
    return tool_page(lang, 'vlookup', side, stack)


def build_cleaner(lang):
    t = TOOL_BY_SLUG['cleaner']
    ti = t['i18n'][lang]
    side = '''<div class="panel">
  <h2>''' + T(lang, 'cl.h2') + '''</h2>
  <div class="field"><label class="check"><input type="checkbox" id="use-header" checked><span>''' + T(lang, 'cl.use_header') + '''<small>''' + T(lang, 'cl.use_header_small') + '''</small></span></label></div>
  <div class="field"><span class="field-label">''' + T(lang, 'cl.opt_label') + '''</span>
    <label class="check"><input type="checkbox" id="opt-space" checked><span>''' + T(lang, 'cl.space') + '''<small>''' + T(lang, 'cl.space_small') + '''</small></span></label>
    <label class="check"><input type="checkbox" id="opt-empty"><span>''' + T(lang, 'cl.empty') + '''<small>''' + T(lang, 'cl.empty_small') + '''</small></span></label>
  </div>
  <div class="field"><label class="field-label" for="case-mode">''' + T(lang, 'cl.case_label') + '''</label>
    <select class="select" id="case-mode">
      <option value="none" selected>''' + T(lang, 'cl.case_none') + '''</option>
      <option value="upper">''' + T(lang, 'cl.case_upper') + '''</option>
      <option value="lower">''' + T(lang, 'cl.case_lower') + '''</option>
      <option value="title">''' + T(lang, 'cl.case_title') + '''</option>
    </select>
    <p class="note">''' + T(lang, 'cl.case_small') + '''</p>
  </div>
  <div class="field">
    <label class="check"><input type="checkbox" id="opt-split"><span>''' + T(lang, 'cl.split') + '''<small>''' + T(lang, 'cl.split_small') + '''</small></span></label>
    <div class="sub-field" id="split-opts" hidden>
      <label class="field-label" for="split-col">''' + T(lang, 'cl.split_col') + '''</label>
      <select class="select" id="split-col" disabled></select>
      <label class="field-label" for="split-delim">''' + T(lang, 'cl.split_delim') + '''</label>
      <input class="input" id="split-delim" type="text" maxlength="8" value="," placeholder="''' + A(T(lang, 'cl.split_delim_ph')) + '''" spellcheck="false" autocomplete="off">
    </div>
  </div>
  <div class="field">
    <label class="check"><input type="checkbox" id="opt-merge"><span>''' + T(lang, 'cl.merge') + '''<small>''' + T(lang, 'cl.merge_small') + '''</small></span></label>
    <div class="sub-field" id="merge-opts" hidden>
      <span class="field-label">''' + T(lang, 'cl.merge_cols') + '''</span>
      <div class="key-cols" id="merge-cols"></div>
      <label class="field-label" for="merge-sep">''' + T(lang, 'cl.merge_sep') + '''</label>
      <input class="input" id="merge-sep" type="text" maxlength="16" value=" " placeholder="''' + A(T(lang, 'cl.merge_sep_ph')) + '''" spellcheck="false" autocomplete="off">
      <p class="note">''' + T(lang, 'cl.merge_sep_note') + '''</p>
    </div>
  </div>
  <div class="field"><label class="check"><input type="checkbox" id="opt-formula"><span>''' + T(lang, 'cl.formula') + '''<small>''' + T(lang, 'cl.formula_small') + '''</small></span></label></div>
  <div class="field"><label class="field-label" for="out-format">''' + T(lang, 'cl.out_format_label') + '''</label>
    <select class="select" id="out-format"><option value="xlsx" selected>''' + T(lang, 'cl.out_xlsx') + '''</option><option value="csv">''' + T(lang, 'cl.out_csv') + '''</option></select>
  </div>
  <div class="field"><label class="check"><input type="checkbox" id="csv-safe"><span>''' + T(lang, 'common.csv_safe') + '''<small>''' + T(lang, 'common.csv_safe_small') + '''</small></span></label></div>
  <div class="field"><button class="btn btn-primary btn-block" id="run-btn" type="button" disabled>''' + T(lang, 'cl.run') + '''</button></div>
  <p class="note format-note" id="format-note">''' + T(lang, 'cl.format_note') + '''</p>
</div>'''
    stack = (
        drop_panel(lang, ti['dropStrong'], ti['dropHint'], ACCEPT_TABLE) + '\n'
        + paste_panel(lang) + '\n'
        '<p class="status" id="status" role="status" aria-live="polite"></p>\n'
        '<section class="panel" id="editor-panel" hidden>\n  ' + editor_head() + '\n'
        '  <div class="field" id="sheet-field" hidden><label class="field-label" for="sheet-select">' + T(lang, 'common.sheet_select') + '</label>'
        '<select class="select" id="sheet-select"><option>' + T(lang, 'common.sheet_placeholder') + '</option></select></div>\n'
        '  <dl class="info-grid" id="info-grid"></dl>\n  ' + preview_block(lang) + '\n</section>\n'
        + result_panel_std(
            lang,
            '  <div class="stat-cards" id="result-cards"></div>\n'
            '  <h3>' + T(lang, 'cl.result_h') + '</h3>\n'
            '  <div class="grid-scroll" id="result-preview" role="region" aria-label="' + A(T(lang, 'cl.result_h')) + '" tabindex="0"></div>\n'
            '  <p class="grid-cap" id="result-cap"></p>\n'
        )
    )
    return tool_page(lang, 'cleaner', side, stack)



# ── 홈 ───────────────────────────────────────────────────
def build_home(lang):
    h = HOME[lang]
    i = LANGS.index(lang)
    tool_cards = []
    for t in TOOLS:
        ti = t['i18n'][lang]
        href = t['slug'] + '.html'
        tag = ('<span class="tool-tag">' + A(ti['tag']) + '</span>') if ti.get('tag') else ''
        tool_cards.append(
            '<a class="tool-card" href="' + href + '">' + tag + '<span class="tool-ico tone-' + str(t['tone']) + '" aria-hidden="true">' + icon_svg(t['slug']) + '</span>'
            '<h3>' + t['name'][i] + '</h3><p>' + t['short'][i] + '</p><span class="tool-open">' + h['tool_open'] + '</span></a>'
        )
    combos = []
    for slug, title, body, go in h['combos']:
        combos.append('<a class="combo-card" href="' + slug + '"><strong>' + title + '</strong><span>' + body + '</span><span class="combo-go">' + go + '</span></a>')
    whys = []
    for ic, title, body in h['why']:
        whys.append('<div class="why-card"><span class="ico" aria-hidden="true">' + WHY_ICONS[ic] + '</span><h3>' + title + '</h3><p>' + body + '</p></div>')
    hows = []
    for k, (title, body) in enumerate(h['how']):
        hows.append('<div class="how-card"><span class="how-num" aria-hidden="true">' + str(k + 1) + '</span><h3>' + title + '</h3><p>' + body + '</p></div>')
    faqs = []
    for k, (q, a) in enumerate(h['faq']):
        faqs.append('<details' + (' open' if k == 0 else '') + '><summary>' + A(q) + '</summary><p>' + A(a) + '</p></details>')

    rows_html = ''.join(
        '<span class="gh">' + x + '</span>' for x in ('이름', '연락처', '지역', '상태')) if lang == 'ko' else ''.join(
        '<span class="gh">' + x + '</span>' for x in (('Name', 'Contact', 'Region', 'Status') if lang == 'en' else ('氏名', '連絡先', '地域', '状態')))
    for r_i, r in enumerate(h['hero_rows']):
        for c_i, v in enumerate(r):
            cls = ''
            if c_i in (0, 1) and '***' in v or (c_i == 1 and '****' in v):
                cls = ' class="masked"'
            elif c_i == 3 and r_i == 1:
                cls = ' class="dup"'
            elif c_i == 3 and r_i == 3:
                cls = ' class="new"'
            rows_html += '<span' + cls + '>' + A(v) + '</span>'
    chips = {
        'ko': '<span class="sheet-chip hot">서버 전송 0%</span><span class="sheet-chip">중복 12건 제거</span><span class="sheet-chip">개인정보 48건 마스킹</span><span class="sheet-chip">추가 3 · 수정 2</span>',
        'en': '<span class="sheet-chip hot">0% uploaded</span><span class="sheet-chip">12 duplicates removed</span><span class="sheet-chip">48 PII masked</span><span class="sheet-chip">3 added · 2 changed</span>',
        'ja': '<span class="sheet-chip hot">送信 0%</span><span class="sheet-chip">重複 12 件を削除</span><span class="sheet-chip">個人情報 48 件をマスク</span><span class="sheet-chip">追加 3・変更 2</span>',
    }[lang]
    noscript = {
        'ko': 'SheetFeather 도구는 JavaScript로 동작합니다. 브라우저에서 JavaScript를 허용해 주세요.',
        'en': 'SheetFeather tools run on JavaScript. Please allow JavaScript in your browser.',
        'ja': 'SheetFeather のツールは JavaScript で動作します。ブラウザで JavaScript を許可してください。',
    }[lang]

    main = (
        '<main id="main" class="wrap">\n'
        '  <section class="hero hero-split">\n'
        '    <div class="hero-copy">\n'
        '      <span class="hero-badge">' + ICON_LOCK + h['badge'] + '</span>\n'
        '      <h1>' + h['h1'] + '</h1>\n'
        '      <p class="lead">' + h['lead'] + '</p>\n'
        '      <div class="hero-cta"><a class="btn btn-primary" href="#tools">' + h['cta1'] + '</a>'
        '<a class="btn btn-ghost" href="csv-excel.html">' + h['cta2'] + '</a></div>\n'
        '    </div>\n'
        '    <div class="hero-art">\n'
        '      <div class="sheet-card" aria-hidden="true">\n'
        '        <div class="sheet-bar"><span class="sd"></span><span class="sd"></span><span class="sd"></span>'
        '<span class="sheet-file">' + h['hero_file'] + '</span><span class="sheet-local">100% local</span></div>\n'
        '        <div class="sheet-grid">' + rows_html + '</div>\n'
        '        <div class="sheet-chips">' + chips + '</div>\n'
        '      </div>\n'
        '      <div class="art-cap"><span>SheetFeather</span><span>XLSX · CSV · JSON · SQL · 100% local</span></div>\n'
        '    </div>\n'
        '  </section>\n'
        '  <section class="home-sec" id="tools">\n'
        '    <div class="sec-head"><h2>' + h['sec_tools_h'] + '</h2><p>' + h['sec_tools_p'] + '</p></div>\n'
        '    <div class="tools-grid">\n' + '\n'.join(tool_cards) + '\n    </div>\n'
        '  </section>\n'
        '<section class="home-sec" id="combos">\n'
        '    <div class="sec-head"><h2>' + h['sec_combo_h'] + '</h2><p>' + h['sec_combo_p'] + '</p></div>\n'
        '    <div class="combo-grid">' + ''.join(combos) + '</div>\n  </section>\n'
        '  <section class="home-sec">\n    <div class="sec-head"><h2>' + h['sec_why_h'] + '</h2></div>\n'
        '    <div class="why-grid">' + ''.join(whys) + '</div>\n  </section>\n'
        '  <section class="home-sec">\n    <div class="sec-head"><h2>' + h['sec_how_h'] + '</h2></div>\n'
        '    <div class="how-grid">' + ''.join(hows) + '</div>\n  </section>\n'
        '<section class="section" id="faq">\n<h2>' + h['faq_h'] + '</h2>\n<div class="faq">\n' + '\n'.join(faqs) + '\n</div>\n</section>\n'
        + sister_banner(lang) + '\n  <noscript><p class="notice" style="margin-top:16px">' + noscript + '</p></noscript>\n</main>'
    )
    lds = [
        website_ld(lang, h['desc']), faq_ld(h['faq']),
        crumbs_ld(lang, [('SheetFeather', 'index')]),
    ]
    return page_html(lang, 'index', h['title'], h['desc'], lds, main, BASE_SCRIPTS)


# ── 정책 · 소개 페이지 ─────────────────────────────────────
def doc_page(lang, page, title, desc, main_html, lds=None, keywords=''):
    main = '<main id="main" class="wrap">\n' + main_html + '\n' + sister_banner(lang) + '\n</main>'
    return page_html(lang, page, title, desc, lds or [], main, BASE_SCRIPTS, keywords=keywords)


def build_about(lang):
    a = ABOUT[lang]
    i = LANGS.index(lang)
    tools_li = ''.join('<li><a href="' + t['slug'] + '.html">' + t['name'][i] + '</a> — ' + t['short'][i] + '</li>' for t in TOOLS)
    if lang == 'ko':
        body = '''<div class="page-head"><p class="crumbs"><a href="./">SheetFeather</a> › <span>소개</span></p>
    <h1>SheetFeather 소개</h1>
    <p class="lead">엑셀·CSV 데이터를 서버로 보내지 않고 브라우저 안에서만 처리하는 무료 데이터 도구 11종입니다.</p></div>
  <div class="doc">
    <h2>왜 만들었나요</h2>
    <p>회사 매출표, 고객 명단, 인사 자료처럼 민감한 Excel·CSV 파일은 보안 때문에 AI 챗봇이나 외부 변환 사이트에 올리기 어렵습니다. SheetFeather는 파일이 기기 밖으로 나가지 않는 <b>브라우저 로컬 처리</b>만으로 실무에서 가장 자주 쓰는 표 작업 11가지(VLOOKUP 병합, 데이터 클리너 포함)를 제공합니다. 파일 없이 표를 붙여넣거나 샘플 데이터로 바로 써 볼 수도 있습니다.</p>
    <h2>제공 도구 11종</h2>
    <ul>''' + tools_li + '''</ul>
    <h2>어떻게 동작하나요</h2>
    <p>사이트에 함께 들어 있는 <b>SheetJS(xlsx)</b>, <b>PapaParse</b>, <b>fflate</b> 라이브러리로 파일을 브라우저 메모리 안에서 읽고 처리합니다. 서버로 파일을 보내는 코드가 없고, 페이지의 CSP(Content-Security-Policy)도 <code>connect-src 'none'</code>으로 외부 통신을 막아 두었습니다. 한 번 페이지를 연 뒤에는 인터넷 연결이 없어도 도구가 동작합니다.</p>
    <h2>다국어</h2>
    <p>모든 도구 화면은 한국어, English, 日本語 세 언어로 제공됩니다. 화면 오른쪽 위의 언어 메뉴에서 언제든 바꿀 수 있습니다.</p>
    <h2>다루는 범위</h2>
    <p>SheetFeather는 순수 표·데이터 처리 전용입니다. 셀 값과 표 구조를 다루며 서식·차트·수식 재계산·VBA 매크로는 옮기지 않습니다.</p>
    <h2>자매 사이트</h2>
    <p>같은 방식으로 파일을 서버로 보내지 않고 처리하는 자매 사이트가 있습니다. <a href="https://imgfeather.com/" rel="noopener">ImgFeather</a>(이미지·PDF 33종), <a href="https://doowoki1.github.io/audio-feather/" rel="noopener">MP3Feather</a>(오디오 14종), <a href="https://doowoki1.github.io/clip-feather/" rel="noopener">ClipFeather</a>(영상·쇼츠 12종)입니다.</p>
    <div class="box"><h2>문의</h2>
      <p>버그 신고·기능 제안·광고·제휴 문의는 아래 메일로 보내 주세요.</p>
      <div class="contact-card"><div><div class="file-sub">이메일</div><a class="contact-mail" href="mailto:''' + EMAIL + '''">''' + EMAIL + '''</a></div></div>
    </div>
  </div>'''
        return doc_page(lang, 'about.html', '소개 — SheetFeather', a['desc'], body,
                        [crumbs_ld('ko', [('SheetFeather', 'index'), ('소개', 'about.html')])])
    if lang == 'en':
        body = '''<div class="page-head"><p class="crumbs"><a href="./">SheetFeather</a> › <span>About</span></p>
    <h1>About SheetFeather</h1>
    <p class="lead">Eleven free spreadsheet tools that process Excel and CSV data entirely inside your browser.</p></div>
  <div class="doc">
    <h2>Why it exists</h2>
    <p>Company spreadsheets, customer lists and HR data are often too sensitive to paste into an AI chat or an online converter. SheetFeather gives you the eleven most common table tasks (including VLOOKUP merge and a data cleaner) with <b>browser-local processing</b> — your files never leave your device. You can also paste a table or try the sample data without a file.</p>
    <h2>The eleven tools</h2>
    <ul>''' + tools_li + '''</ul>
    <h2>How it works</h2>
    <p>Files are read and processed in browser memory with <b>SheetJS (xlsx)</b>, <b>PapaParse</b> and <b>fflate</b> bundled with the site. There is no code that uploads files, and the page CSP sets <code>connect-src 'none'</code> so no network requests can be made. Once a page is loaded, the tools work offline.</p>
    <h2>Languages</h2>
    <p>Every tool screen is available in English, Korean and Japanese. Switch languages at any time from the menu at the top right.</p>
    <h2>Scope</h2>
    <p>SheetFeather is a pure tabular data tool. It handles cell values and table structure, not formatting, charts, formula recalculation or VBA macros.</p>
    <h2>Contact</h2>
    <p>Bug reports, feature ideas and partnerships: <a class="contact-mail" href="mailto:''' + EMAIL + '''">''' + EMAIL + '''</a></p>
  </div>'''
        return doc_page(lang, 'about.html', a['title'], a['desc'], body,
                        [crumbs_ld('en', [('SheetFeather', 'index'), ('About', 'about.html')])])
    body = '''<div class="page-head"><p class="crumbs"><a href="./">SheetFeather</a> › <span>About</span></p>
    <h1>SheetFeather について</h1>
    <p class="lead">Excel・CSV データをサーバーへ送らず、ブラウザ内だけで処理する無料データツール 11 種です。</p></div>
  <div class="doc">
    <h2>作った理由</h2>
    <p>社内の売上表・顧客名簿・人事資料は、セキュリティ上 AI チャットや外部の変換サイトに貼れません。SheetFeather はファイルが端末の外に出ない<b>ブラウザ内処理</b>だけで、実務でよく使う表作業 11 種（VLOOKUP 結合・データクリーナーを含む）を提供します。ファイルなしで表を貼り付けたり、サンプルデータで試したりもできます。</p>
    <h2>11 種のツール</h2>
    <ul>''' + tools_li + '''</ul>
    <h2>仕組み</h2>
    <p>ファイルはサイトに同梱した <b>SheetJS（xlsx）</b>・<b>PapaParse</b>・<b>fflate</b> を使い、ブラウザのメモリ内で読み込み・処理します。アップロードするコードはなく、CSP も <code>connect-src 'none'</code> として外部通信を禁止しています。一度ページを開けば、オフラインでも動作します。</p>
    <h2>言語</h2>
    <p>すべてのツール画面は日本語・韓国語・英語の 3 言語で提供しています。右上の言語メニューからいつでも切り替えられます。</p>
    <h2>対応範囲</h2>
    <p>SheetFeather は純粋な表データ処理専用です。セルの値と表の構造を扱い、書式・グラフ・数式の再計算・VBA マクロは引き継ぎません。</p>
    <h2>お問い合わせ</h2>
    <p><a class="contact-mail" href="mailto:''' + EMAIL + '''">''' + EMAIL + '''</a></p>
  </div>'''
    return doc_page(lang, 'about.html', a['title'], a['desc'], body,
                    [crumbs_ld('ja', [('SheetFeather', 'index'), ('About', 'about.html')])])


def build_privacy(lang):
    if lang == 'ko':
        title, desc = '개인정보처리방침 — SheetFeather', 'SheetFeather는 파일 내용을 수집하지 않으며 모든 처리는 브라우저 안에서만 이루어집니다.'
        body = '''<div class="page-head"><p class="crumbs"><a href="./">SheetFeather</a> › <span>개인정보처리방침</span></p>
    <h1>개인정보처리방침</h1>
    <p class="updated">최종 업데이트: 2026년 12월 20일</p></div>
  <div class="doc">
    <h2>1. 핵심 요약</h2>
    <p>SheetFeather는 사용자가 올리거나 붙여넣은 표와 파일, 그 내용을 <b>수집하지 않습니다.</b> 모든 변환·병합·정리·마스킹·비교·편집은 사용자의 브라우저 안에서만 실행되며, 파일이 서버로 전송되지 않습니다.</p>
    <h2>2. 처리하는 정보</h2>
    <ul>
      <li><b>파일·붙여넣은 내용:</b> 서버로 전송·저장하지 않습니다. 브라우저 메모리에서만 처리되고 새로고침하면 사라집니다.</li>
      <li><b>브라우저 저장소:</b> 로그인·계정이 없으며, 도구는 쿠키나 브라우저 저장소(localStorage·IndexedDB)에 파일 내용을 저장하지 않습니다.</li>
      <li><b>접속 기록:</b> 사이트는 GitHub Pages에서 제공되며, 호스팅 사업자가 서비스 제공·보안을 위해 접속 IP·브라우저 정보·요청 시각 등 일반 서버 로그를 기록할 수 있습니다.</li>
      <li><b>분석·광고:</b> 현재 사이트에는 자체 분석 도구나 광고 스크립트가 포함되어 있지 않습니다. 추후 도입하는 경우 이 방침을 갱신해 안내합니다.</li>
    </ul>
    <h2>3. 외부 링크</h2>
    <p>본 사이트에는 자매 사이트(ImgFeather, MP3Feather, ClipFeather)로 이동하는 링크가 있습니다. 링크를 눌러 이동한 사이트의 정보 처리에는 그 사이트의 개인정보처리방침이 적용됩니다.</p>
    <h2>4. 사용자의 권리</h2>
    <p>SheetFeather는 파일 내용을 보관하지 않으므로, 보관된 개인정보의 열람·정정·삭제를 요청할 대상 데이터가 없습니다. 문의 사항은 아래 이메일로 연락해 주세요.</p>
    <h2>5. 문의</h2>
    <p>이메일: <a class="contact-mail" href="mailto:''' + EMAIL + '''">''' + EMAIL + '''</a></p>
    <h2>6. 방침 변경</h2>
    <p>이 방침이 바뀌면 이 페이지에 변경 내용과 날짜를 게시합니다.</p>
  </div>'''
        return doc_page(lang, 'privacy.html', title, desc, body,
                        [crumbs_ld('ko', [('SheetFeather', 'index'), ('개인정보처리방침', 'privacy.html')])])
    if lang == 'en':
        title, desc = 'Privacy Policy — SheetFeather', 'SheetFeather never collects your files or their contents; everything runs inside your browser.'
        body = '''<div class="page-head"><p class="crumbs"><a href="./">SheetFeather</a> › <span>Privacy Policy</span></p>
    <h1>Privacy Policy</h1>
    <p class="updated">Last updated: December 20, 2026</p></div>
  <div class="doc">
    <h2>1. Summary</h2>
    <p>SheetFeather does <b>not collect</b> the files or pasted tables you load, or their contents. All conversion, merging, cleaning, masking, comparison and editing runs inside your browser, and no file is uploaded to a server.</p>
    <h2>2. Information we handle</h2>
    <ul>
      <li><b>Files and pasted content:</b> never sent to or stored on a server. They are processed in browser memory only and disappear when you reload the page.</li>
      <li><b>Browser storage:</b> there are no accounts or logins, and the tools do not store file contents in cookies, localStorage or IndexedDB.</li>
      <li><b>Access logs:</b> the site is hosted on GitHub Pages; the hosting provider may keep standard server logs (IP address, browser information, request time) to operate and secure the service.</li>
      <li><b>Analytics &amp; ads:</b> this site includes no analytics or advertising scripts. If we add them, we will update this policy first.</li>
    </ul>
    <h2>3. External links</h2>
    <p>Links to our sister sites (ImgFeather, MP3Feather, ClipFeather) are provided for convenience. Their own privacy policies apply once you leave this site.</p>
    <h2>4. Your rights</h2>
    <p>Because we do not store file contents, we hold no personal data from your files to access, correct or delete. For any question, contact us by email.</p>
    <h2>5. Contact</h2>
    <p>Email: <a class="contact-mail" href="mailto:''' + EMAIL + '''">''' + EMAIL + '''</a></p>
    <h2>6. Changes</h2>
    <p>Changes to this policy will be posted on this page with a new date.</p>
  </div>'''
        return doc_page(lang, 'privacy.html', title, desc, body,
                        [crumbs_ld('en', [('SheetFeather', 'index'), ('Privacy Policy', 'privacy.html')])])
    title, desc = 'プライバシーポリシー — SheetFeather', 'SheetFeather はファイルの内容を収集しません。すべての処理はブラウザ内で行われます。'
    body = '''<div class="page-head"><p class="crumbs"><a href="./">SheetFeather</a> › <span>プライバシーポリシー</span></p>
    <h1>プライバシーポリシー</h1>
    <p class="updated">最終更新日：2026 年 12 月 20 日</p></div>
  <div class="doc">
    <h2>1. 概要</h2>
    <p>SheetFeather は、読み込んだり貼り付けたりしたファイルや表とその内容を<b>収集しません</b>。変換・結合・整理・マスク・比較・編集はすべてブラウザ内で実行され、ファイルはサーバーへ送信されません。</p>
    <h2>2. 取り扱う情報</h2>
    <ul>
      <li><b>ファイル・貼り付けた内容：</b>サーバーへ送信・保存しません。ブラウザのメモリ内でのみ処理され、再読み込みすると消えます。</li>
      <li><b>ブラウザ保存領域：</b>アカウント・ログインはなく、ファイルの内容を Cookie・localStorage・IndexedDB に保存しません。</li>
      <li><b>アクセスログ：</b>当サイトは GitHub Pages で提供されており、ホスティング事業者がサービス提供・セキュリティのため一般的なサーバーログ（IP アドレス・ブラウザ情報・リクエスト日時など）を記録する場合があります。</li>
      <li><b>分析・広告：</b>現在のサイトには独自の分析ツールや広告スクリプトは含まれていません。導入する場合は本ポリシーを更新してお知らせします。</li>
    </ul>
    <h2>3. 外部リンク</h2>
    <p>姉妹サイト（ImgFeather・MP3Feather・ClipFeather）へのリンクがあります。移動先での情報の取り扱いには、それぞれのプライバシーポリシーが適用されます。</p>
    <h2>4. 利用者の権利</h2>
    <p>ファイルの内容を保存していないため、開示・訂正・削除の対象となるデータはありません。ご質問はメールでご連絡ください。</p>
    <h2>5. お問い合わせ</h2>
    <p>メール：<a class="contact-mail" href="mailto:''' + EMAIL + '''">''' + EMAIL + '''</a></p>
    <h2>6. 変更</h2>
    <p>本ポリシーを変更する場合は、このページに変更内容と日付を掲載します。</p>
  </div>'''
    return doc_page(lang, 'privacy.html', title, desc, body,
                    [crumbs_ld('ja', [('SheetFeather', 'index'), ('プライバシーポリシー', 'privacy.html')])])


def build_terms(lang):
    if lang == 'ko':
        title, desc = '이용약관 — SheetFeather', 'SheetFeather 무료 데이터 도구 11종의 이용 조건입니다.'
        body = '''<div class="page-head"><p class="crumbs"><a href="./">SheetFeather</a> › <span>이용약관</span></p>
    <h1>이용약관</h1>
    <p class="updated">최종 업데이트: 2026년 12월 20일</p></div>
  <div class="doc">
    <h2>1. 서비스 내용</h2>
    <p>SheetFeather는 Excel·CSV 파일과 붙여넣은 표를 브라우저 안에서 처리하는 무료 도구 11종을 제공합니다. 모든 도구는 회원가입 없이 무료로 이용할 수 있습니다.</p>
    <h2>2. 사용자의 파일과 권리</h2>
    <p>사용자가 올리거나 붙여넣은 파일과 그 결과물에 대한 모든 권리는 사용자에게 있습니다. SheetFeather는 파일을 서버로 전송하거나 보관하지 않으며, 결과물에 워터마크를 넣지 않습니다.</p>
    <h2>3. 주의 사항</h2>
    <ul>
      <li>도구는 <b>있는 그대로</b> 제공되며, 변환·마스킹·비교 결과의 완전성과 정확성을 보증하지 않습니다. 특히 개인정보 마스킹은 패턴 기반 자동 감지이므로 외부 공유 전 미리보기로 확인해 주세요.</li>
      <li>원본 파일은 언제나 별도로 보관해 주세요. 처리 결과로 인한 데이터 손실이나 업무상 손해에 대해 SheetFeather는 책임을 지지 않습니다.</li>
      <li>불법적인 목적이나 타인의 권리를 침해하는 용도로 서비스를 이용할 수 없습니다.</li>
    </ul>
    <h2>4. 서비스 변경·중단</h2>
    <p>도구의 기능은 예고 없이 추가·변경·중단될 수 있습니다.</p>
    <h2>5. 준거법</h2>
    <p>이 약관은 대한민국 법률에 따라 해석됩니다.</p>
    <h2>6. 문의</h2>
    <p>이메일: <a class="contact-mail" href="mailto:''' + EMAIL + '''">''' + EMAIL + '''</a></p>
  </div>'''
        return doc_page(lang, 'terms.html', title, desc, body,
                        [crumbs_ld('ko', [('SheetFeather', 'index'), ('이용약관', 'terms.html')])])
    if lang == 'en':
        title, desc = 'Terms of Use — SheetFeather', 'Terms for using the eleven free SheetFeather spreadsheet tools.'
        body = '''<div class="page-head"><p class="crumbs"><a href="./">SheetFeather</a> › <span>Terms of Use</span></p>
    <h1>Terms of Use</h1>
    <p class="updated">Last updated: December 20, 2026</p></div>
  <div class="doc">
    <h2>1. The service</h2>
    <p>SheetFeather provides eleven free tools that process Excel and CSV files and pasted tables inside your browser. All tools are free and require no account.</p>
    <h2>2. Your files and rights</h2>
    <p>You keep all rights to the files and tables you load and to the results. SheetFeather does not upload or store your files and adds no watermark to results.</p>
    <h2>3. Cautions</h2>
    <ul>
      <li>The tools are provided <b>as is</b>, without warranty of completeness or accuracy. PII masking is pattern-based automatic detection — review the preview before sharing a file.</li>
      <li>Always keep your original files. SheetFeather is not liable for data loss or business damage resulting from using the tools.</li>
      <li>Do not use the service for unlawful purposes or to infringe the rights of others.</li>
    </ul>
    <h2>4. Changes</h2>
    <p>Features may be added, changed or discontinued without notice.</p>
    <h2>5. Contact</h2>
    <p>Email: <a class="contact-mail" href="mailto:''' + EMAIL + '''">''' + EMAIL + '''</a></p>
  </div>'''
        return doc_page(lang, 'terms.html', title, desc, body,
                        [crumbs_ld('en', [('SheetFeather', 'index'), ('Terms of Use', 'terms.html')])])
    title, desc = '利用規約 — SheetFeather', 'SheetFeather の無料データツール 11 種の利用条件です。'
    body = '''<div class="page-head"><p class="crumbs"><a href="./">SheetFeather</a> › <span>利用規約</span></p>
    <h1>利用規約</h1>
    <p class="updated">最終更新日：2026 年 12 月 20 日</p></div>
  <div class="doc">
    <h2>1. サービス内容</h2>
    <p>SheetFeather は Excel・CSV ファイルや貼り付けた表をブラウザ内で処理する無料ツール 11 種を提供します。すべて登録不要・無料でご利用いただけます。</p>
    <h2>2. 利用者のファイルと権利</h2>
    <p>読み込んだファイルや表、結果物の権利はすべて利用者に帰属します。SheetFeather はファイルをサーバーへ送信・保存せず、結果に透かしも入れません。</p>
    <h2>3. 注意事項</h2>
    <ul>
      <li>ツールは<b>現状有姿</b>で提供され、変換・マスク・比較結果の完全性や正確性を保証しません。特に個人情報のマスクはパターンによる自動検出のため、外部共有前にプレビューでご確認ください。</li>
      <li>元のファイルは必ず別途保管してください。ツールの利用により生じたデータの消失や業務上の損害について、SheetFeather は責任を負いません。</li>
      <li>違法な目的や第三者の権利を侵害する用途で利用することはできません。</li>
    </ul>
    <h2>4. サービスの変更・停止</h2>
    <p>機能は予告なく追加・変更・停止されることがあります。</p>
    <h2>5. お問い合わせ</h2>
    <p>メール：<a class="contact-mail" href="mailto:''' + EMAIL + '''">''' + EMAIL + '''</a></p>
  </div>'''
    return doc_page(lang, 'terms.html', title, desc, body,
                    [crumbs_ld('ja', [('SheetFeather', 'index'), ('利用規約', 'terms.html')])])


# ── 404 · sitemap · robots · manifest ─────────────────────
def build_404():
    main = '''<main id="main" class="wrap">
  <div class="page-head">
    <p class="crumbs"><a href="./">SheetFeather</a> › <span>404</span></p>
    <h1>페이지를 찾을 수 없습니다</h1>
    <p class="lead">주소가 바뀌었거나 삭제된 페이지입니다. 아래에서 원하는 데이터 도구를 골라 보세요.</p>
  </div>
  <section class="home-sec"><div class="tools-grid">''' + '\n'.join(
        '<a class="tool-card" href="' + t['slug'] + '.html"><span class="tool-ico tone-' + str(t['tone']) + '" aria-hidden="true">' + icon_svg(t['slug']) + '</span><h3>' + t['name'][0] + '</h3><p>' + t['short'][0] + '</p><span class="tool-open">도구 열기 →</span></a>'
        for t in TOOLS) + '''</div></section>
</main>'''
    return page_html('ko', '404.html', '404 — 페이지를 찾을 수 없습니다 | SheetFeather', '요청한 페이지를 찾을 수 없습니다.', [], main, BASE_SCRIPTS, alt_langs=('ko',), noindex=True)


def build_sitemap():
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    pages = ['index', 'about.html', 'privacy.html', 'terms.html'] + [t['slug'] + '.html' for t in TOOLS]
    for page in pages:
        for lang in LANGS:
            lines.append('  <url>')
            lines.append('    <loc>' + ABS(lang, page) + '</loc>')
            for code in LANGS:
                lines.append('    <xhtml:link rel="alternate" hreflang="' + code + '" href="' + ABS(code, page) + '"/>')
            lines.append('    <xhtml:link rel="alternate" hreflang="x-default" href="' + ABS('ko', page) + '"/>')
            lines.append('    <lastmod>' + BUILD_DATE + '</lastmod>')
            lines.append('  </url>')
    lines.append('</urlset>')
    return '\n'.join(lines) + '\n'


ROBOTS = '''User-agent: Yeti
Allow: /

User-agent: *
Allow: /

Sitemap: https://doowoki1.github.io/sheet-feather/sitemap.xml
'''

MANIFEST = {
    'name': 'SheetFeather — 엑셀·CSV 데이터 도구 11종',
    'short_name': 'SheetFeather',
    'description': 'CSV ↔ Excel 변환, JSON·Markdown·HTML·SQL 변환, 인코딩 복구, VLOOKUP 병합, 데이터 클리너, 합치기, 쪼개기, 중복 제거, 개인정보 마스킹, 파일 비교, 온라인 표 편집기. 파일은 서버로 전송되지 않고 브라우저 안에서만 처리됩니다.',
    'lang': 'ko',
    'start_url': './',
    'scope': './',
    'display': 'standalone',
    'background_color': '#f3f8f4',
    'theme_color': '#14532d',
    'categories': ['productivity', 'business', 'utilities'],
    'icons': [
        {'src': 'favicon.svg', 'sizes': 'any', 'type': 'image/svg+xml', 'purpose': 'any'},
        {'src': 'icon-192.png', 'sizes': '192x192', 'type': 'image/png', 'purpose': 'any'},
        {'src': 'icon-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any'},
        {'src': 'icon-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'},
    ],
    'shortcuts': [
        {'name': 'CSV ↔ Excel 변환', 'url': './csv-excel.html'},
        {'name': '온라인 표 편집기', 'url': './editor.html'},
        {'name': '개인정보 마스킹', 'url': './masking.html'},
        {'name': 'VLOOKUP 병합', 'url': './vlookup.html'},
        {'name': '데이터 클리너', 'url': './cleaner.html'},
    ],
}

README = '''# SheetFeather — 엑셀 · CSV · 데이터 로컬 도구 11종 (한국어 · English · 日本語)

**100% 브라우저 처리 · 서버 전송 0% · 로그인 없음 · 무료 무제한**

CSV ↔ Excel 변환부터 JSON·Markdown·HTML Table·SQL INSERT 변환, 깨진 한글 인코딩 복구, VLOOKUP 키 병합, 데이터 클리너, 합치기, 쪼개기, 중복 제거, 개인정보 마스킹, 두 파일 비교, 온라인 표 뷰어·빠른 편집기까지 —
파일이 기기 밖으로 나가지 않는 정적 웹앱(HTML + CSS + Vanilla JS)입니다.

## 도구 11종 (한국어 / English / 日本語)

| 도구 | 파일 | 설명 |
| --- | --- | --- |
| CSV ↔ Excel 변환 | `csv-excel.html` | CSV ↔ XLSX 상호 변환 (구분자·인코딩·시트 선택, XLS·ODS 입력, 앞자리 0·긴 숫자 보호, 붙여넣기·샘플) |
| Excel/CSV → JSON · Markdown · HTML · SQL | `to-json-md.html` | JSON·JSON Lines·Markdown·HTML Table·SQL INSERT (붙여넣기·샘플) |
| CSV 인코딩 복구 | `encoding-fix.html` | UTF-8 / UTF-8 BOM / EUC-KR / Shift-JIS / UTF-16 자동 감지·변환 |
| 엑셀·CSV 합치기 | `merge.html` | 아래로 이어붙이기(헤더 기준 정렬) / 시트별로 묶기 |
| 엑셀·CSV 쪼개기 | `split.html` | N행 단위 분할 / 컬럼 값 기준 분리 → ZIP |
| 중복 행 제거 · 정리 | `dedupe.html` | 중복 제거(전체 열·특정 열), 빈 행·빈 열·공백 정리 (붙여넣기·샘플) |
| 개인정보 일괄 마스킹 | `masking.html` | 이름·전화·이메일·주민/사업자/계좌/카드번호 자동 감지, 열 전체 가림 (붙여넣기·샘플) |
| 두 엑셀·CSV 비교 | `diff.html` | 추가·삭제·수정 행 하이라이트 + 차이점 보고서(XLSX) |
| 온라인 표 뷰어 · 빠른 편집기 | `editor.html` | 붙여넣기·업로드, 셀 편집·정렬·실시간 검색·찾기 바꾸기·행열 뒤집기·열 삭제·열 숨기기 → XLSX/CSV, 전체 시트 함께 저장 |
| VLOOKUP · 키 기준 두 파일 병합 | `vlookup.html` | 기준 표 A의 키로 참조 표 B를 찾아 열을 붙이기 (Left/Inner Join, 매칭·미매칭 요약, 붙여넣기·샘플) |
| 데이터 클리너 | `cleaner.html` | 공백 정리, 빈 행·열 제거, 대소문자 변환, 열 나누기·합치기, 수식 주입 방지 (붙여넣기·샘플) |

- **한국어**: `/` (루트) — 11종 도구 + `index.html`, `about.html`, `privacy.html`, `terms.html`, `404.html`
- **English**: `/en/` — 11종 도구 + `index.html`, `about.html`, `privacy.html`, `terms.html`
- **日本語**: `/ja/` — 11종 도구 + `index.html`, `about.html`, `privacy.html`, `terms.html`
- 모든 도구 화면의 정적 라벨은 빌드 시 언어별 HTML로 생성하고, 동적 메시지는 `assets/i18n.js`의 `ko/en/ja` 사전을 `common.js`의 `SF.t(key, vars)`로 참조합니다.

## 폴더 구조

```
.
├── index.html, <tool>.html        # 한국어 페이지 (11종 도구 + about/privacy/terms)
├── en/, ja/                       # 영문·일문 페이지 (11종 도구 + 랜딩·정책)
├── assets/
│   ├── style.css                  # 공통 스타일 (Feather 패밀리 룩, 그린+앰버)
│   ├── i18n.js                    # ko/en/ja UI·샘플 데이터 사전 (src-js/i18n.js의 난독화 배포본)
│   ├── common.js                  # 공용 유틸 (src-js/common.js의 난독화 배포본)
│   ├── <tool>.js                  # 도구별 로직 11개 (src-js에서 난독화한 배포본)
│   ├── og.png, ...                # OG 이미지
│   └── vendor/                    # 오프라인 번들 (외부 CDN 없음, 난독화 제외)
│       ├── xlsx.full.min.js       # SheetJS CE 0.20.3 (Apache-2.0)
│       ├── papaparse.min.js       # PapaParse 5.5.3 (MIT)
│       └── fflate.min.js          # fflate (MIT)
├── src-js/                        # 자체 JS 원본 소스 13개 (난독화·허용 도메인 잠금 전)
├── scripts/                       # 빌드·난독화·검사·E2E·CI 도구
│   ├── build.py, content.py, content_i18n.py   # HTML·sitemap·README·src-js/i18n.js 생성
│   ├── obfuscate.py, obfuscate.mjs             # src-js → assets 난독화 + 허용 도메인 잠금
│   ├── check_static.py, e2e_test.py            # 정적 무결성 점검 · Playwright E2E 557건
│   ├── guard_check.py                          # 허용/차단 도메인 가드 검증
│   ├── make_fixtures.py, make_fixtures_v2.py   # E2E 샘플 파일 생성 → scripts/fixtures/
│   ├── fixtures/                               # E2E 샘플 파일 (커밋됨)
│   ├── requirements.txt, package.json          # Python · Node 의존성
│   └── gen_images.py, smoke.py, shots_v11.py   # 아이콘·OG 생성 · 빠른 스모크
├── .github/workflows/ci.yml       # GitHub Actions CI (check_static + e2e_test)
├── favicon.ico, favicon.svg, favicon-32.png, apple-touch-icon.png, icon-192.png, icon-512.png
├── manifest.webmanifest
├── robots.txt, sitemap.xml        # 11종 도구 + 정적 페이지 × ko/en/ja, hreflang 포함
├── .nojekyll
└── 404.html
```

## 빌드 · 테스트

```bash
# 1) 의존성 (최초 1회)
pip install -r scripts/requirements.txt
python -m playwright install --with-deps chromium
(cd scripts && npm install)          # javascript-obfuscator (난독화용)

# 2) HTML · sitemap · README · src-js/i18n.js 생성
python3 scripts/build.py

# 3) 자체 JS 난독화 + 허용 도메인 잠금 → assets/*.js
python3 scripts/obfuscate.py

# 4) 정적 무결성 점검 (ERRORS 0 기대)
python3 scripts/check_static.py

# 5) E2E 테스트 557건 (콘솔 에러 0 · CSP 위반 0 기대)
python3 scripts/e2e_test.py

# (선택) 허용/차단 도메인 가드 검증
python3 scripts/guard_check.py
```

- `scripts/build.py`는 HTML과 `src-js/i18n.js`만 갱신하며 `assets/*.js`는 건드리지 않습니다. 빌드 후에는 `python3 scripts/obfuscate.py`로 난독화 산출물을 다시 만들어야 합니다.
- E2E 샘플 파일은 `scripts/fixtures/`에 커밋되어 있으며, `python3 scripts/make_fixtures.py && python3 scripts/make_fixtures_v2.py`로 재생성할 수 있습니다.
- GitHub Actions(`.github/workflows/ci.yml`)가 `main` push · PR마다 `check_static.py`와 `e2e_test.py`를 실행합니다.

## 보안 · 프라이버시 구조

- 파일을 서버로 보내는 코드가 전혀 없습니다. 모든 처리는 브라우저 메모리 안에서 실행됩니다.
- 모든 페이지의 CSP: `default-src 'none'`, `connect-src 'none'`(네트워크 요청 차단), `script-src 'self'`(+ JSON-LD 해시), `form-action 'none'`.
- 외부 CDN·폰트·분석 스크립트를 쓰지 않습니다. `assets/vendor/`의 라이브러리를 사이트에 함께 번들해 오프라인에서도 동작합니다.
- 자체 제작 JS(`assets/*.js`, `assets/vendor/` 제외)는 원본(`src-js/`)을 CSP 안전 옵션으로 압축·난독화해 배포하며, 허용 도메인(`doowoki1.github.io`, `sheetfeather.com`, `www.sheetfeather.com`, `localhost`, `127.0.0.1`) 외의 호스트에서는 실행되지 않는 가드가 들어 있습니다.
- 쿠키·localStorage·IndexedDB를 사용하지 않습니다(업로드한 파일 내용을 어디에도 저장하지 않음).
- Excel은 순수 표·데이터 처리만 수행합니다(서식·차트·수식 재계산·VBA 매크로 미지원).

## 배포

- GitHub Pages(저장소 루트, legacy 빌드) 기준입니다. `.nojekyll` 포함.
- canonical·sitemap·robots의 기본 주소는 `https://doowoki1.github.io/sheet-feather/` 입니다.
  커스텀 도메인(예: sheetfeather.com)을 연결하면 `CNAME`을 추가하고, 빌드 스크립트의 `BASE`를 바꿔 재생성하세요.
- HTML·sitemap·README는 `scripts/build.py`, 난독화된 `assets/i18n.js`는 `scripts/obfuscate.py`가 생성합니다. 두 스크립트 모두 저장소 안에 있습니다.

## 라이선스

- 사이트 코드: 프로젝트 소유자.
- `assets/vendor/xlsx.full.min.js` — SheetJS Community Edition, Apache License 2.0 (`assets/vendor/xlsx.LICENSE.txt`)
- `assets/vendor/papaparse.min.js` — PapaParse, MIT (`assets/vendor/papaparse.LICENSE.txt`)
- `assets/vendor/fflate.min.js` — fflate, MIT (https://github.com/101arrowz/fflate)
'''


def write(rel_path, text):
    p = OUT / rel_path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding='utf-8')


def build_i18n_js():
    return ('/* SheetFeather — i18n UI strings & sample data (ko/en/ja). Generated by build.py */\n'
            'window.SF_I18N = ' + json.dumps(I18N, ensure_ascii=False, indent=2) + ';\n')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # 홈 · 정책
    for lang in LANGS:
        d = LANG_DIR[lang]
        write(d + 'index.html', build_home(lang))
        write(d + 'about.html', build_about(lang))
        write(d + 'privacy.html', build_privacy(lang))
        write(d + 'terms.html', build_terms(lang))
    # 도구 11종 × 3개 언어
    builders = [build_csv_excel, build_to_json_md, build_encoding_fix, build_merge,
                build_split, build_dedupe, build_masking, build_diff, build_editor,
                build_vlookup, build_cleaner]
    for lang in LANGS:
        d = LANG_DIR[lang]
        for b in builders:
            slug = b.__name__.replace('build_', '').replace('_', '-')
            write(d + slug + '.html', b(lang))
    write('src-js/i18n.js', build_i18n_js())
    write('404.html', build_404())
    write('sitemap.xml', build_sitemap())
    write('robots.txt', ROBOTS)
    write('manifest.webmanifest', json.dumps(MANIFEST, ensure_ascii=False, indent=2) + '\n')
    write('README.md', README)
    (OUT / '.nojekyll').write_text('', encoding='utf-8')
    skip = {'.git', 'node_modules', '__pycache__', 'shots', 'downloads', '.obf'}
    names = sorted(str(p.relative_to(OUT)) for p in OUT.rglob('*')
                   if p.is_file() and not (set(p.relative_to(OUT).parts) & skip))
    print('built', len(names), 'files in', OUT)
    for n in names:
        print(' ', n)


if __name__ == '__main__':
    main()
