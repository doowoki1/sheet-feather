#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SheetFeather v11 스크린샷 (로컬 또는 라이브) — tool-vlookup.png, tool-cleaner.png, mobile-home.png."""
import functools
import http.server
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SHOTS = HERE / 'shots'
SHOTS.mkdir(exist_ok=True)
ROOT = HERE.parent
PORT = 8783


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    live = '--live' in sys.argv
    base = 'https://doowoki1.github.io/sheet-feather/'
    if not live:
        socketserver.ThreadingTCPServer.allow_reuse_address = True
        httpd = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=str(ROOT)))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base = 'http://127.0.0.1:%d/' % PORT
    tag = 'live-' if live else ''
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--no-sandbox'])
        ctx = b.new_context(viewport={'width': 1280, 'height': 940})
        page = ctx.new_page()
        errs = []
        page.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errs.append(str(e)))
        # vlookup
        page.goto(base + 'vlookup.html', wait_until='load')
        page.wait_for_timeout(250)
        page.click('#sample-btn')
        page.wait_for_selector('#result-preview tbody tr', timeout=10000)
        page.wait_for_timeout(250)
        page.screenshot(path=str(SHOTS / (tag + 'tool-vlookup.png')))
        print('saved', tag + 'tool-vlookup.png')
        # cleaner
        page.goto(base + 'cleaner.html', wait_until='load')
        page.wait_for_timeout(250)
        page.click('#sample-btn')
        page.wait_for_selector('#result-preview tbody tr', timeout=10000)
        page.check('#opt-empty')
        page.check('#opt-split')
        page.wait_for_timeout(200)
        page.screenshot(path=str(SHOTS / (tag + 'tool-cleaner.png')))
        print('saved', tag + 'tool-cleaner.png')
        # home desktop (v11)
        page.goto(base + 'index.html', wait_until='load')
        page.wait_for_timeout(250)
        page.screenshot(path=str(SHOTS / (tag + 'home-desktop.png')))
        print('saved', tag + 'home-desktop.png')
        ctx.close()
        # mobile
        mctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        mp = mctx.new_page()
        mp.goto(base + 'index.html', wait_until='load')
        mp.wait_for_timeout(300)
        mp.screenshot(path=str(SHOTS / (tag + 'mobile-home.png')))
        print('saved', tag + 'mobile-home.png')
        mp.goto(base + 'vlookup.html', wait_until='load')
        mp.wait_for_timeout(250)
        mp.click('#sample-btn')
        mp.wait_for_selector('#result-preview tbody tr', timeout=10000)
        mp.wait_for_timeout(250)
        mp.screenshot(path=str(SHOTS / (tag + 'mobile-vlookup.png')), full_page=False)
        print('saved', tag + 'mobile-vlookup.png')
        mctx.close()
        b.close()
        print('console errors:', len(errs), errs[:3])
        if errs:
            sys.exit(1)


if __name__ == '__main__':
    main()
