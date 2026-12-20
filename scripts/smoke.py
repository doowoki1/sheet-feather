#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""빠른 스모크: 홈·도구 페이지 로드, 콘솔 에러/CSP 위반 확인, 스크린샷."""
import functools
import http.server
import socketserver
import threading
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = Path(__file__).resolve().parent / 'shots'
SHOTS.mkdir(exist_ok=True)
PORT = 8781


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Quiet, directory=str(ROOT))
    httpd = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), handler)
    httpd.daemon_threads = True
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd


def main():
    serve()
    pages = ['index.html', 'csv-excel.html', 'to-json-md.html', 'encoding-fix.html', 'merge.html',
             'split.html', 'dedupe.html', 'masking.html', 'diff.html', 'editor.html', 'vlookup.html', 'cleaner.html', 'about.html', 'privacy.html',
             'terms.html', 'en/index.html', 'en/editor.html', 'en/vlookup.html', 'ja/index.html', 'ja/editor.html', 'ja/cleaner.html', '404.html']
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        ctx = b.new_context(viewport={'width': 1280, 'height': 900})
        for pg_name in pages:
            page = ctx.new_page()
            errs = []
            page.on('console', lambda m: errs.append(m.type + ': ' + m.text) if m.type == 'error' else None)
            page.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            page.goto('http://127.0.0.1:%d/%s' % (PORT, pg_name), wait_until='load')
            page.wait_for_timeout(300)
            title = page.title()
            print('%-22s %s | errors=%d %s' % (pg_name, 'OK' if not errs else 'ERR', len(errs), errs[:3]))
            if pg_name == 'index.html':
                page.screenshot(path=str(SHOTS / 'home-desktop.png'), full_page=False)
            page.close()
        # mobile home
        mctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        mp = mctx.new_page()
        mp.goto('http://127.0.0.1:%d/index.html' % PORT, wait_until='load')
        mp.wait_for_timeout(300)
        mp.screenshot(path=str(SHOTS / 'home-mobile.png'), full_page=False)
        b.close()
    print('done')


if __name__ == '__main__':
    main()
