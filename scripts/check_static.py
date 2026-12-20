#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SheetFeather 정적 무결성 점검: 내부 링크·자산·CSP 해시·sitemap·외부 리소스."""
import base64
import hashlib
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parent.parent
BASE = 'https://doowoki1.github.io/sheet-feather/'
errors = []
warns = []


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.scripts = []
        self.in_script = False
        self.script_attrs = None
        self.buf = ''
        self.title = ''
        self.in_title = False
        self.meta = {}
        self.links_rel = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in ('a', 'link'):
            for k in ('href',):
                if k in d:
                    self.links.append((tag, d.get('rel', ''), d[k]))
                    if tag == 'link' and 'rel' in d:
                        self.links_rel.append(d)
        if tag in ('script', 'img', 'iframe'):
            if 'src' in d:
                self.links.append((tag, '', d['src']))
        if tag == 'script':
            self.in_script = True
            self.script_attrs = d
            self.buf = ''
        if tag == 'title':
            self.in_title = True
        if tag == 'meta':
            key = d.get('property') or d.get('name') or d.get('http-equiv')
            if key:
                self.meta[key.lower()] = d.get('content', '')

    def handle_endtag(self, tag):
        if tag == 'script' and self.in_script:
            self.in_script = False
            self.scripts.append((self.script_attrs, self.buf))
        if tag == 'title':
            self.in_title = False

    def handle_data(self, data):
        if self.in_script:
            self.buf += data
        if self.in_title:
            self.title += data


def main():
    htmls = sorted(p for p in ROOT.rglob('*.html'))
    for p in htmls:
        rel = str(p.relative_to(ROOT))
        text = p.read_text(encoding='utf-8')
        pr = P()
        pr.feed(text)
        if not pr.title.strip():
            errors.append(rel + ': <title> 없음')
        if not pr.meta.get('description'):
            errors.append(rel + ': description 없음')
        if not pr.meta.get('content-security-policy'):
            errors.append(rel + ': CSP 없음')
        if 'canonical' not in text:
            errors.append(rel + ': canonical 없음')
        csp = pr.meta.get('content-security-policy', '')
        if "connect-src 'none'" not in csp:
            errors.append(rel + ': connect-src none 아님')
        # scripts
        for attrs, body in pr.scripts:
            typ = (attrs.get('type') or '').lower()
            if 'src' in attrs:
                if attrs['src'].startswith('http'):
                    errors.append(rel + ': 외부 스크립트 ' + attrs['src'])
            elif typ == 'application/ld+json':
                h = "'sha256-" + base64.b64encode(hashlib.sha256(body.encode('utf-8')).digest()).decode() + "'"
                if h not in csp:
                    errors.append(rel + ': JSON-LD 해시 CSP 불일치')
            else:
                errors.append(rel + ': 인라인 실행 스크립트 존재')
        # links
        for tag, relattr, href in pr.links:
            if href.startswith(('http://', 'https://')):
                if tag == 'link' and 'stylesheet' in relattr:
                    errors.append(rel + ': 외부 스타일시트 ' + href)
                continue
            if href.startswith(('mailto:', 'data:', '#')):
                continue
            target = href.split('#')[0].split('?')[0]
            if not target:
                continue
            tp = (p.parent / target).resolve()
            if target.endswith('/'):
                tp = tp / 'index.html'
            if not tp.exists():
                errors.append(rel + ': 깨진 링크 ' + href + ' → ' + str(tp))
        # og image
        og = pr.meta.get('og:image', '')
        if og and og.startswith(BASE):
            f = ROOT / og[len(BASE):]
            if not f.exists():
                errors.append(rel + ': og:image 파일 없음 ' + og)
    # sitemap
    sm = (ROOT / 'sitemap.xml').read_text(encoding='utf-8')
    locs = re.findall(r'<loc>([^<]+)</loc>', sm)
    for u in locs:
        if not u.startswith(BASE):
            errors.append('sitemap: BASE 아님 ' + u)
            continue
        f = u[len(BASE):] or 'index.html'
        if not (ROOT / f).exists():
            errors.append('sitemap: 없는 파일 ' + u)
    print('pages:', len(htmls), '| sitemap urls:', len(locs))
    # 필수 파일
    for need in ['index.html', 'about.html', 'privacy.html', 'terms.html', '404.html', 'robots.txt', 'sitemap.xml',
                 'manifest.webmanifest', '.nojekyll', 'favicon.ico', 'favicon.svg', 'favicon-32.png', 'apple-touch-icon.png',
                 'icon-192.png', 'icon-512.png', 'assets/og.png', 'assets/style.css', 'assets/common.js',
                 'assets/vendor/xlsx.full.min.js', 'assets/vendor/papaparse.min.js', 'assets/vendor/fflate.min.js',
                 'en/index.html', 'ja/index.html']:
        if not (ROOT / need).exists():
            errors.append('필수 파일 없음: ' + need)
    TOOLS11 = ['csv-excel', 'to-json-md', 'encoding-fix', 'merge', 'split', 'dedupe', 'masking', 'diff', 'editor', 'vlookup', 'cleaner']
    for t in TOOLS11:
        if not (ROOT / (t + '.html')).exists():
            errors.append('도구 페이지 없음: ' + t + '.html')
        for lang in ('en', 'ja'):
            if not (ROOT / lang / (t + '.html')).exists():
                errors.append('다국어 도구 페이지 없음: ' + lang + '/' + t + '.html')
    if not (ROOT / 'assets' / 'i18n.js').exists():
        errors.append('필수 파일 없음: assets/i18n.js')
    # 영문·일문 페이지에 한국어 잔존 검사 (언어 전환 메뉴 라벨 제외)
    hangul = re.compile(r'[\uAC00-\uD7A3]+')
    allowed = {'한국어', '한'}
    for p in htmls:
        rel = str(p.relative_to(ROOT))
        if not (rel.startswith('en/') or rel.startswith('ja/')):
            continue
        text = p.read_text(encoding='utf-8')
        text = re.sub(r'<div class="lang-switch".*?</div>', '', text, flags=re.S)
        text = re.sub(r'<nav class="foot-links foot-lang".*?</nav>', '', text, flags=re.S)
        text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.S)
        text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.S)
        # JSON-LD 안의 스크립트도 위에서 제거됨
        bad = [m.group(0) for m in hangul.finditer(text) if m.group(0) not in allowed]
        if bad:
            errors.append(rel + ': 한국어 잔존 ' + ', '.join(sorted(set(bad))[:6]))
    print('ERRORS:', len(errors))
    for e in errors:
        print('  -', e)
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
