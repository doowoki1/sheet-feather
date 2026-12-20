#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SheetFeather 허용 도메인 가드 검증 — 허용 호스트에서는 실행, 그 외 호스트에서는 차단 확인.

저장소 루트(index.html + assets/*.js)를 로컬 HTTPS 서버로 띄우고,
Chromium 의 --host-resolver-rules 로 테스트 호스트 이름을 모두 127.0.0.1 로 보낸 뒤
- 허용 호스트(doowoki1.github.io, sheetfeather.com, www.sheetfeather.com, localhost, 127.0.0.1):
  window.SF / window.SF_I18N 이 정의되고 콘솔 에러·CSP 위반 0
- 차단 호스트(유사 도메인 포함): 두 전역이 정의되지 않음
을 확인합니다. 통과 못 하면 exit 1.
"""
import json
import os
import shutil
import ssl
import subprocess
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PORT = 8788

ALLOWED_HOSTS = ['localhost', '127.0.0.1', 'doowoki1.github.io',
                 'sheetfeather.com', 'www.sheetfeather.com']
BLOCKED_HOSTS = ['evil.example', 'sheetfeather.com.evil.example', 'evil-sheetfeather.com',
                 'doowoki1.github.io.evil.example', 'github.io', 'localhost.evil.example',
                 '127.0.0.1.evil.example', 'www.sheetfeather.com.evil.example']
GLOBALS = ['SF', 'SF_I18N']

INIT = r"""
window.__cspv = [];
document.addEventListener('securitypolicyviolation', e => window.__cspv.push({d: e.effectiveDirective, u: e.blockedURI}));
"""


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def make_cert(tmpdir, hosts):
    cert = os.path.join(tmpdir, 'cert.pem')
    key = os.path.join(tmpdir, 'key.pem')
    san = ','.join('DNS:' + h for h in hosts)
    subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                    '-keyout', key, '-out', cert, '-days', '2', '-subj', '/CN=localhost',
                    '-addext', 'subjectAltName=' + san],
                   check=True, capture_output=True)
    return cert, key


def serve(port, cert, key):
    srv = ThreadingHTTPServer(('127.0.0.1', port), partial(Quiet, directory=str(ROOT)))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    hosts = ALLOWED_HOSTS + BLOCKED_HOSTS
    rules = ', '.join('MAP %s 127.0.0.1' % h for h in hosts)
    tmpdir = tempfile.mkdtemp(prefix='sf-guard-')
    results = []
    try:
        cert, key = make_cert(tmpdir, hosts)
        srv = serve(PORT, cert, key)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=['--no-sandbox', '--ignore-certificate-errors',
                                              '--host-resolver-rules=' + rules])
            for host in hosts:
                ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
                ctx.add_init_script(INIT)
                page = ctx.new_page()
                errs = []
                page.on('pageerror', lambda e: errs.append(str(e)[:160]))
                page.on('console', lambda m: errs.append(m.text[:160]) if m.type == 'error' else None)
                url = 'https://%s:%d/index.html' % (host, PORT)
                status = None
                defined = []
                csp = []
                try:
                    resp = page.goto(url, wait_until='load', timeout=20000)
                    status = resp.status if resp else None
                    page.wait_for_timeout(400)
                    gl = page.evaluate(
                        "(names) => names.map(n => ({n, defined: typeof window[n] !== 'undefined'}))",
                        GLOBALS)
                    defined = [g['n'] for g in gl if g['defined']]
                    csp = page.evaluate('window.__cspv || []')
                except Exception as exc:  # noqa
                    errs.append('probe-error: ' + str(exc)[:140])
                expect_allow = host in ALLOWED_HOSTS
                if expect_allow:
                    ok = (len(defined) == len(GLOBALS)) and not errs and not csp and status == 200
                else:
                    ok = (len(defined) == 0)
                rec = {'host': host, 'expect': 'ALLOW' if expect_allow else 'BLOCK',
                       'defined': defined, 'status': status, 'pageErrors': errs[:2],
                       'csp': csp[:2], 'ok': ok}
                results.append(rec)
                print(('PASS' if ok else 'FAIL'), '%-34s' % host,
                      'allow' if expect_allow else 'block', 'defined=', defined,
                      'status=', status, 'errs=', len(errs), 'csp=', len(csp), flush=True)
                ctx.close()
            browser.close()
        srv.shutdown()
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    bad = [r for r in results if not r['ok']]
    out = HERE / 'guard_test_results.json'
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('\n== guard test: %d/%d pass == -> %s' % (len(results) - len(bad), len(results), out))
    if bad:
        for b in bad:
            print('BAD:', json.dumps(b, ensure_ascii=False))
        raise SystemExit(1)


if __name__ == '__main__':
    main()
